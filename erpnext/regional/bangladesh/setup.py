# Copyright (c) 2026, ClickNBalance and contributors
# For license information, please see license.txt

"""Bangladesh setup. Everything created here is a starting value that users can edit or delete:
existing records are never overwritten, so re-running it is safe."""

import json
import os

import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.custom.doctype.property_setter.property_setter import make_property_setter
from frappe.utils import flt

from erpnext.setup.setup_wizard.operations.taxes_setup import get_or_create_tax_group

SETTINGS = "Bangladesh Tax Settings"

# settings field: (account name, account number in the Bangladesh charts, root type)
ACCOUNTS = {
	"input_vat_account": ("Input VAT", "1310", "Asset"),
	"vds_receivable_account": ("VDS Receivable", "1320", "Asset"),
	"advance_income_tax_account": ("Advance Income Tax", "1330", "Asset"),
	"output_vat_account": ("Output VAT", "2310", "Liability"),
	"vds_payable_account": ("VDS Payable", "2320", "Liability"),
	"tds_payable_account": ("TDS Payable", "2330", "Liability"),
	"sd_payable_account": ("Supplementary Duty Payable", "2340", "Liability"),
	"vat_current_account": ("VAT Current Account", "2350", "Liability"),
	"non_claimable_vat_account": ("VAT Not Claimable", "6510", "Expense"),
}


def setup(company=None, patch=True):
	make_custom_fields()
	set_tin_label()
	create_masters()
	# off for other countries
	if frappe.db.exists("Print Format", "Mushak 6.3"):
		frappe.db.set_value("Print Format", "Mushak 6.3", "disabled", 0)


def update_regional_tax_settings(country, company):
	"""Called once for every new Bangladeshi company."""
	setup()
	setup_company_taxes(company)


def load(name):
	with open(os.path.join(os.path.dirname(__file__), "data", f"{name}.json"), encoding="utf-8") as f:
		return json.load(f)


def create_masters():
	for group in ("PSR Available", "PSR Missing"):
		if not frappe.db.exists("Tax Withholding Group", group):
			frappe.get_doc({"doctype": "Tax Withholding Group", "group_name": group}).insert(
				ignore_permissions=True
			)

	masters = load("masters")
	for doctype, key in (
		("VAT Registration Status", "status_name"),
		("Tax Document Type", "document_type"),
		("VDS Service", "service_name"),
		("Business Tax Profile", "profile_name"),
	):
		for row in masters[doctype]:
			if not frappe.db.exists(doctype, row[key]):
				frappe.get_doc({"doctype": doctype, **row}).insert(ignore_permissions=True)


def setup_company_taxes(company, profile=None):
	"""Create accounts, settings, tax templates and TDS categories for one company."""
	settings = get_or_make_settings(company)

	chart = frappe.db.get_value("Company", company, "chart_of_accounts")
	if not (profile or settings.business_tax_profile):
		profile = frappe.db.get_value("Business Tax Profile", {"chart_of_accounts": chart}) or "Trading"

	if profile and frappe.db.exists("Business Tax Profile", profile):
		settings.business_tax_profile = profile

	for fieldname, (account_name, number, root_type) in ACCOUNTS.items():
		if not settings.get(fieldname):
			settings.set(fieldname, get_or_create_account(company, account_name, number, root_type))

	settings.flags.ignore_permissions = True
	settings.save()

	created = []
	if settings.business_tax_profile:
		created += create_tax_templates(settings)
	created += create_tds_categories(settings)
	return created


def get_or_make_settings(company):
	if frappe.db.exists(SETTINGS, company):
		return frappe.get_doc(SETTINGS, company)
	return frappe.get_doc(
		{
			"doctype": SETTINGS,
			"company": company,
			"psr_available_group": "PSR Available",
			"psr_missing_group": "PSR Missing",
		}
	)


def get_or_create_account(company, account_name, number, root_type):
	filters = {"company": company, "is_group": 0, "root_type": root_type}
	if existing := frappe.db.get_value("Account", {**filters, "account_name": account_name}):
		return existing

	if root_type == "Expense":
		parent = frappe.db.get_value(
			"Account",
			{
				"company": company,
				"is_group": 1,
				"account_name": ("in", ["Taxes and Duties", "Indirect Expenses"]),
			},
		) or frappe.db.get_value(
			"Account", {"company": company, "is_group": 1, "root_type": "Expense"}, order_by="lft asc"
		)
	else:
		parent = get_or_create_tax_group(company, root_type)

	# use a code only in charts that have codes, and only if it is free
	uses_codes = frappe.db.get_value("Account", parent, "account_number")
	taken = frappe.db.exists("Account", {"company": company, "account_number": number})
	account = frappe.get_doc(
		{
			"doctype": "Account",
			"company": company,
			"account_name": account_name,
			"account_number": number if uses_codes and not taken else None,
			"parent_account": parent,
			"account_type": "Tax",
			"is_group": 0,
		}
	)
	account.insert(ignore_permissions=True)
	return account.name


def create_tax_templates(settings):
	"""Create the templates listed in the company's Business Tax Profile, skipping existing titles."""
	profile = frappe.get_doc("Business Tax Profile", settings.business_tax_profile)
	company = settings.company
	cost_center = frappe.get_cached_value("Company", company, "cost_center")
	created = []

	for row in profile.templates:
		doctype = f"{row.template_for} Taxes and Charges Template"
		if frappe.db.exists(doctype, {"title": row.title, "company": company}):
			continue

		taxes = []
		sales = row.template_for == "Sales"
		claimable = sales or row.treatment == "Claimable"
		if flt(row.supplementary_duty_rate):
			taxes.append(
				{
					"charge_type": "On Net Total",
					"account_head": settings.sd_payable_account
					if sales
					else settings.non_claimable_vat_account,
					"description": _("Supplementary Duty"),
					"rate": row.supplementary_duty_rate,
					"cost_center": cost_center,
				}
			)

		taxes.append(
			{
				"charge_type": "On Previous Row Total" if taxes else "On Net Total",
				"row_id": 1 if taxes else None,
				"account_head": settings.output_vat_account
				if sales
				else (settings.input_vat_account if claimable else settings.non_claimable_vat_account),
				"description": _("VAT {0}%").format(f"{flt(row.vat_rate):g}"),
				"rate": row.vat_rate,
				"cost_center": cost_center,
			}
		)
		if not sales:
			for tax in taxes:
				tax["add_deduct_tax"] = "Add"
				# VAT that cannot be claimed is part of the cost of what was bought
				tax["category"] = "Total" if claimable else "Valuation and Total"

		has_default = frappe.db.exists(doctype, {"company": company, "is_default": 1})
		doc = frappe.get_doc(
			{
				"doctype": doctype,
				"title": row.title,
				"company": company,
				"is_default": 1 if row.is_default and not has_default else 0,
				"taxes": taxes,
			}
		)
		doc.insert(ignore_permissions=True)
		created.append((doctype, doc.name))

	return created


def create_tds_categories(settings):
	"""Add the starting TDS categories, or this company's account to those that exist."""
	data = load("tds")
	created = []
	for row in data["categories"]:
		if frappe.db.exists("Tax Withholding Category", row["name"]):
			doc = frappe.get_doc("Tax Withholding Category", row["name"])
			if any(d.company == settings.company for d in doc.accounts):
				continue
		else:
			doc = frappe.new_doc("Tax Withholding Category")
			doc.name = row["name"]
			doc.category_name = row["label"]
			doc.tax_deduction_basis = "Net Total"
			# with no cumulative threshold, every bill is taxed and a return gives the tax back
			doc.disable_cumulative_threshold = 0
			doc.disable_transaction_threshold = 1
			add_rates(doc, row["rate"], data["from_date"], data["to_date"], settings)

		doc.append("accounts", {"company": settings.company, "account": settings.tds_payable_account})
		doc.save(ignore_permissions=True)
		created.append(("Tax Withholding Category", doc.name))
	return created


def add_rates(category, rate, from_date, to_date, settings):
	"""One row for each PSR group and one for parties without a group."""
	higher = flt(rate) * (1 + flt(settings.psr_missing_surcharge) / 100)
	for group, value in (
		(None, rate),
		(settings.psr_available_group, rate),
		(settings.psr_missing_group, higher),
	):
		category.append(
			"rates",
			{
				"tax_withholding_group": group,
				"tax_withholding_rate": value,
				"from_date": from_date,
				"to_date": to_date,
			},
		)


def set_tin_label():
	"""Tax ID is the TIN in Bangladesh. A label the user has set is kept."""
	for doctype in ("Supplier", "Customer", "Company"):
		for prop, value in (("label", "TIN"), ("description", "Taxpayer's Identification Number")):
			if not frappe.db.exists(
				"Property Setter", {"doc_type": doctype, "field_name": "tax_id", "property": prop}
			):
				make_property_setter(
					doctype, "tax_id", prop, value, "Data", validate_fields_for_doctype=False
				)


def make_custom_fields():
	def party_fields(is_supplier):
		label = "Supplier" if is_supplier else "Customer"
		# A section placed after a standard field moves past the end of the Tax tab,
		# so the sections here follow a custom field.
		fields = [
			dict(
				fieldname="bin_no",
				label="BIN",
				fieldtype="Data",
				insert_after="tax_id",
				in_standard_filter=1,
				description="Business Identification Number for VAT",
			),
			dict(
				fieldname="vat_status",
				label="Tax Status",
				fieldtype="Link",
				options="VAT Registration Status",
				insert_after="bin_no" if is_supplier else "tax_withholding_category",
				in_standard_filter=1,
			),
		]
		if is_supplier:
			fields += [
				dict(
					fieldname="vds_service",
					label="Usual VDS Service",
					fieldtype="Link",
					options="VDS Service",
					insert_after="tax_withholding_group",
					description="Used on purchase invoices when the item has no VDS service",
				),
				dict(
					fieldname="bd_tax_section",
					label="Proof of Submission of Return (PSR)",
					fieldtype="Section Break",
					insert_after="vds_service",
				),
				dict(
					fieldname="psr_available",
					label="PSR Available",
					fieldtype="Select",
					options="No\nYes",
					default="No",
					insert_after="bd_tax_section",
					in_standard_filter=1,
					description="Decides which TDS rate is used",
				),
				dict(fieldname="bd_tax_column", fieldtype="Column Break", insert_after="psr_available"),
				dict(
					fieldname="psr_tax_year",
					label="PSR Tax Year",
					fieldtype="Data",
					insert_after="bd_tax_column",
					depends_on="eval:doc.psr_available=='Yes'",
				),
				dict(
					fieldname="psr_valid_till",
					label="PSR Valid Till",
					fieldtype="Date",
					insert_after="psr_tax_year",
					depends_on="eval:doc.psr_available=='Yes'",
					description="After this date the PSR counts as missing",
				),
			]
		fields += [
			dict(
				fieldname="tax_documents_section",
				label=f"{label} Tax Documents",
				fieldtype="Section Break",
				insert_after="psr_valid_till" if is_supplier else "vat_status",
			),
			dict(
				fieldname="tax_documents",
				label="Tax Documents",
				fieldtype="Table",
				options="Party Tax Document",
				insert_after="tax_documents_section",
			),
		]
		return fields

	create_custom_fields(
		{
			"Supplier": party_fields(True),
			"Customer": party_fields(False),
			"Company": [
				dict(fieldname="bin_no", label="BIN", fieldtype="Data", insert_after="tax_id"),
			],
			"Item": [
				dict(
					fieldname="vds_service",
					label="VDS Service",
					fieldtype="Link",
					options="VDS Service",
					insert_after="purchase_tax_withholding_category",
				),
			],
			"Purchase Invoice": [
				dict(
					fieldname="mushak_63_no",
					label="Supplier's Mushak 6.3 No",
					fieldtype="Data",
					insert_after="bill_no",
				),
				dict(
					fieldname="mushak_63_date",
					label="Mushak 6.3 Date",
					fieldtype="Date",
					insert_after="bill_date",
				),
				dict(
					fieldname="vds_section",
					label="VAT Deducted at Source (VDS)",
					fieldtype="Section Break",
					insert_after="tax_withholding_entries",
					collapsible=1,
					collapsible_depends_on="eval:doc.total_vds",
				),
				dict(
					fieldname="apply_vds",
					label="Deduct VDS",
					fieldtype="Check",
					default="1",
					insert_after="vds_section",
				),
				dict(
					fieldname="edit_vds_rates",
					label="Edit VDS rates on this invoice",
					fieldtype="Check",
					insert_after="apply_vds",
					depends_on="apply_vds",
				),
				dict(fieldname="vds_column", fieldtype="Column Break", insert_after="edit_vds_rates"),
				dict(
					fieldname="total_vds",
					label="Total VDS",
					fieldtype="Currency",
					options="currency",
					read_only=1,
					no_copy=1,
					insert_after="vds_column",
				),
				dict(
					fieldname="vds_certificate",
					label="Mushak 6.6 Certificate",
					fieldtype="Link",
					options="VAT Deduction Certificate",
					read_only=1,
					no_copy=1,
					allow_on_submit=1,
					insert_after="total_vds",
				),
			],
			"Purchase Invoice Item": [
				dict(
					fieldname="vds_service",
					label="VDS Service",
					fieldtype="Link",
					options="VDS Service",
					insert_after="apply_tds",
				),
				dict(
					fieldname="vds_rate",
					label="VDS Rate",
					fieldtype="Percent",
					insert_after="vds_service",
					read_only_depends_on="eval:!parent.edit_vds_rates",
				),
				dict(
					fieldname="vds_amount",
					label="VDS Amount",
					fieldtype="Currency",
					options="currency",
					read_only=1,
					no_copy=1,
					insert_after="vds_rate",
				),
				dict(
					fieldname="vds_note",
					label="VDS Note",
					fieldtype="Data",
					read_only=1,
					no_copy=1,
					insert_after="vds_amount",
				),
			],
			"Sales Invoice": [
				dict(
					fieldname="vds_certificate",
					label="Customer's Mushak 6.6",
					fieldtype="Link",
					options="VAT Deduction Certificate",
					read_only=1,
					no_copy=1,
					allow_on_submit=1,
					insert_after="po_date",
				),
			],
		},
		ignore_validate=True,
	)
