# Copyright (c) 2026, ClickNBalance and contributors
# For license information, please see license.txt

import re

import frappe
from frappe import _
from frappe.utils import cstr, flt, getdate

SETTINGS = "Bangladesh Tax Settings"


def get_settings(company):
	"""The company's tax settings, or None when the company does not use them."""
	if company and frappe.db.exists(SETTINGS, company, cache=True):
		return frappe.get_cached_doc(SETTINGS, company)


def is_bangladesh_site():
	return bool(frappe.db.count(SETTINGS))


# ---------------------------------------------------------------- suppliers and customers


def validate_party(doc, method=None):
	if not doc.meta.has_field("bin_no"):
		return

	settings = get_party_settings()
	if not settings:
		return

	# check only what changed, so that a record saved before these rules can still be used
	doc.bin_no = clean_number(doc.bin_no)
	if doc.has_value_changed("bin_no"):
		check_length(_("BIN"), doc.bin_no, settings.bin_length)

	# a foreign party's tax ID does not follow the TIN format
	country = doc.get("country")
	if (
		doc.tax_id
		and doc.has_value_changed("tax_id")
		and (not country or country == "Bangladesh")
		and doc.vat_status != "Foreign Supplier"
	):
		check_length(_("TIN"), clean_number(doc.tax_id), settings.tin_length)

	if (
		doc.vat_status
		and not doc.bin_no
		and (doc.has_value_changed("vat_status") or doc.has_value_changed("bin_no"))
	):
		if frappe.get_cached_value("VAT Registration Status", doc.vat_status, "requires_bin"):
			frappe.throw(
				_("BIN is required because the Tax Status is {0}.").format(frappe.bold(doc.vat_status)),
				title=_("BIN Missing"),
			)


def get_party_settings():
	"""Suppliers are shared by companies, so the default company's settings decide the checks."""
	company = frappe.defaults.get_user_default("Company") or frappe.db.get_single_value(
		"Global Defaults", "default_company"
	)
	if company:
		return get_settings(company)
	if name := frappe.db.get_value(SETTINGS, {}, "name", order_by="creation asc"):
		return frappe.get_cached_doc(SETTINGS, name)


def clean_number(value):
	return re.sub(r"[\s-]", "", cstr(value))


def check_length(label, value, length):
	if not value or not length:
		return
	if not value.isdigit() or len(value) != length:
		frappe.throw(
			_("{0} must have {1} digits. {2} has {3}.").format(
				label, length, frappe.bold(value), len(re.sub(r"\D", "", value))
			),
			title=_("Check the {0}").format(label),
		)


def has_valid_psr(party, on_date=None):
	if party.get("psr_available") != "Yes":
		return False
	valid_till = party.get("psr_valid_till")
	return not valid_till or getdate(valid_till) >= getdate(on_date)


def set_psr_group(doc, settings, party):
	"""Pick the withholding group from the PSR, leaving any other group the user chose.

	The group is set on each bill and not on the supplier: suppliers are shared with companies that do not
	use this rule, and a category without a rate for the group could not be used at all."""
	automatic = {None, "", settings.psr_available_group, settings.psr_missing_group}
	if doc.get("tax_withholding_group") not in automatic:
		return

	valid = has_valid_psr(party, doc.posting_date)
	group = settings.psr_available_group if valid else settings.psr_missing_group
	without = [c for c in get_categories(doc, party) if not has_group_rate(c, group, doc.posting_date)]
	doc.tax_withholding_group = None if without else group
	if without and not valid:
		frappe.msgprint(
			_("{0} has no TDS rate for the group {1}, so the normal rate is used for this supplier.").format(
				frappe.bold(", ".join(without)), frappe.bold(group)
			),
			indicator="orange",
			alert=True,
		)


def get_categories(doc, party):
	if doc.doctype == "Purchase Invoice":
		categories = {d.tax_withholding_category or party.tax_withholding_category for d in doc.items}
	else:
		categories = {doc.get("tax_withholding_category") or party.tax_withholding_category}
	return sorted(filter(None, categories))


def has_group_rate(category, group, on_date):
	return any(
		row.tax_withholding_group == group
		and getdate(row.from_date) <= getdate(on_date) <= getdate(row.to_date)
		for row in frappe.get_cached_doc("Tax Withholding Category", category).rates
	)


# ---------------------------------------------------------------- purchase invoice


def set_withholding_group(doc, method=None):
	"""before_validate of Purchase Invoice, Payment Entry and Journal Entry."""
	if not doc.get("apply_tds") or doc.get("override_tax_withholding_entries") or doc.get("is_return"):
		return

	settings = get_settings(doc.company)
	if not settings or not settings.use_psr_rule:
		return

	if doc.doctype == "Purchase Invoice":
		supplier = doc.supplier
	elif doc.doctype == "Payment Entry":
		supplier = doc.party if doc.party_type == "Supplier" else None
	else:
		supplier = next((d.party for d in doc.accounts if d.party_type == "Supplier" and d.party), None)

	if supplier:
		party = frappe.db.get_value(
			"Supplier",
			supplier,
			["psr_available", "psr_valid_till", "tax_withholding_category"],
			as_dict=True,
		)
		set_psr_group(doc, settings, party)


def get_vds_rate(service, on_date, amount=None):
	"""The rate in force on a date, or None when the service has no rate for it."""
	on_date = getdate(on_date)
	for row in frappe.get_cached_doc("VDS Service", service).rates:
		if getdate(row.from_date) <= on_date and (not row.to_date or getdate(row.to_date) >= on_date):
			if amount is not None and flt(row.minimum_amount) and abs(flt(amount)) < flt(row.minimum_amount):
				return 0
			return flt(row.rate)


def apply_vds(doc):
	"""Work out VDS on each line and keep one deduction row for it in the tax table."""
	if doc.doctype != "Purchase Invoice":
		return

	settings = get_settings(doc.company)
	if not settings or not settings.vds_payable_account:
		return

	active = settings.deduct_vds and doc.apply_vds and doc.is_opening != "Yes"
	usual_service = frappe.get_cached_value("Supplier", doc.supplier, "vds_service") if active else None

	total = 0
	for item in doc.items:
		total += set_line_vds(doc, item, usual_service) if active else clear_line_vds(item)

	doc.total_vds = flt(total, doc.precision("total_vds"))
	if update_vds_row(doc, settings.vds_payable_account):
		payable = doc.grand_total
		doc.calculate_taxes_and_totals()
		if flt(payable - doc.grand_total, doc.precision("grand_total")):
			update_amounts_due(doc)


def update_amounts_due(doc):
	"""Advances, payment schedule and paid amount were worked out before VDS changed the total."""
	from erpnext.accounts.services.payment_schedule import PaymentScheduleService

	if doc.is_return:
		return
	if doc.allocate_advances_automatically and not doc.is_paid:
		doc.set_advances()
		doc.calculate_taxes_and_totals()
	PaymentScheduleService(doc).validate_all_documents_schedule()
	doc.calculate_paid_amount()


def clear_line_vds(item):
	item.vds_amount = 0
	item.vds_note = None
	return 0


def set_line_vds(doc, item, usual_service):
	if not item.vds_service:
		item.vds_service = (
			item.item_code and frappe.get_cached_value("Item", item.item_code, "vds_service")
		) or usual_service

	clear_line_vds(item)
	if not item.vds_service:
		item.vds_rate = 0
		return 0

	service = frappe.get_cached_doc("VDS Service", item.vds_service)
	# a return reverses the VDS at the rate of the original invoice
	if not doc.edit_vds_rates and not (doc.is_return and doc.return_against):
		if service.skip_when_mushak_63 and doc.mushak_63_no:
			item.vds_rate = 0
			item.vds_note = _("No VDS: Mushak 6.3 received")
			return 0

		rate = get_vds_rate(item.vds_service, doc.posting_date, item.base_net_amount)
		if rate is None:
			frappe.throw(
				_("Row #{0}: VDS Service {1} has no rate for {2}. Add one in the VDS Service.").format(
					item.idx,
					frappe.utils.get_link_to_form("VDS Service", item.vds_service),
					frappe.format(doc.posting_date, "Date"),
				),
				title=_("VDS Rate Missing"),
			)
		item.vds_rate = rate
		if not rate:
			item.vds_note = _("No VDS: below the minimum amount")

	item.vds_amount = flt(flt(item.net_amount) * flt(item.vds_rate) / 100, item.precision("vds_amount"))
	return item.vds_amount


def update_vds_row(doc, account):
	"""Return True when the tax table changed and totals must be worked out again."""
	rows = [d for d in doc.taxes if d.account_head == account and d.charge_type == "Actual"]
	if not doc.total_vds:
		for row in rows:
			doc.remove(row)
		reset_idx(doc)
		return bool(rows)

	row = rows[0] if rows else doc.append("taxes", {"account_head": account, "charge_type": "Actual"})
	row.update(
		{
			"category": "Total",
			"add_deduct_tax": "Deduct",
			"tax_amount": doc.total_vds,
			"rate": 0,
			"description": _("VAT deducted at source (VDS)"),
			"cost_center": row.cost_center
			or doc.cost_center
			or frappe.get_cached_value("Company", doc.company, "cost_center"),
		}
	)
	return True


def reset_idx(doc):
	for idx, row in enumerate(doc.taxes, 1):
		row.idx = idx


def delete_settings(doc, method=None):
	"""on_trash of Company: the settings belong to the company and would block deleting it."""
	if frappe.db.exists(SETTINGS, doc.name):
		frappe.delete_doc(SETTINGS, doc.name, ignore_permissions=True, force=True)


def validate_certified_invoice(doc, method=None):
	"""before_cancel: a certificate that lists this invoice must be cancelled first."""
	if (
		doc.get("vds_certificate")
		and frappe.db.get_value("VAT Deduction Certificate", doc.vds_certificate, "docstatus") == 1
	):
		frappe.throw(
			_("Cancel VAT Deduction Certificate {0} before cancelling this invoice.").format(
				frappe.utils.get_link_to_form("VAT Deduction Certificate", doc.vds_certificate)
			)
		)


def get_vat_accounts(company):
	"""(input VAT, output VAT, VAT not claimable) account names of a company."""
	settings = get_settings(company)
	if not settings:
		frappe.throw(
			_("Create Bangladesh Tax Settings for {0} first.").format(frappe.bold(company)),
			title=_("Tax Settings Missing"),
		)
	return settings.input_vat_account, settings.output_vat_account, settings.non_claimable_vat_account
