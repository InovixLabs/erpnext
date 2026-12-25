# Copyright (c) 2026, ClickNBalance and contributors
# For license information, please see license.txt

"""VAT figures shared by the registers and the return summary. Everything is in company currency."""

from collections import defaultdict

import frappe
from frappe import _
from frappe.utils import flt

from erpnext.regional.bangladesh.utils import get_settings


def get_required_settings(company):
	settings = get_settings(company)
	if not settings:
		frappe.throw(
			_("Create Bangladesh Tax Settings for {0} first.").format(frappe.bold(company)),
			title=_("Tax Settings Missing"),
		)
	return settings


def get_invoices(doctype, filters):
	"""Submitted invoices of the period, with their tax rows added up by account."""
	party = "supplier" if doctype == "Purchase Invoice" else "customer"
	fields = [
		"name",
		"posting_date",
		f"{party} as party",
		f"{party}_name as party_name",
		"base_net_total",
		"base_grand_total",
		"is_return",
		"vds_certificate",
	]
	if doctype == "Purchase Invoice":
		fields += ["bill_no", "bill_date", "mushak_63_no", "mushak_63_date"]

	conditions = {
		"docstatus": 1,
		"company": filters.company,
		"posting_date": ("between", [filters.from_date, filters.to_date]),
		"is_opening": ("!=", "Yes"),
	}
	if filters.get(party):
		conditions[party] = filters.get(party)

	# get_list, so that user permissions on companies and parties apply
	invoices = frappe.get_list(
		doctype, filters=conditions, fields=fields, order_by="posting_date, name", limit=0
	)
	if not invoices:
		return []

	names = [d.name for d in invoices]
	taxes = defaultdict(lambda: defaultdict(float))
	purchase = doctype == "Purchase Invoice"
	fields = ["parent", "account_head", "base_tax_amount_after_discount_amount as amount"]
	if purchase:
		fields.append("add_deduct_tax")
	for row in frappe.get_all(
		"Purchase Taxes and Charges" if purchase else "Sales Taxes and Charges",
		filters={"parent": ("in", names), "parenttype": doctype},
		fields=fields,
		limit=0,
	):
		sign = -1 if row.get("add_deduct_tax") == "Deduct" else 1
		taxes[row.parent][row.account_head] += sign * flt(row.amount)

	party_type = "Supplier" if purchase else "Customer"
	details = {
		d.name: d
		for d in frappe.get_all(
			party_type,
			filters={"name": ("in", list({d.party for d in invoices}))},
			fields=["name", "bin_no", "tax_id"],
			limit=0,
		)
	}
	for invoice in invoices:
		invoice.taxes = taxes[invoice.name]
		invoice.bin_no = details[invoice.party].bin_no
		invoice.tin = details[invoice.party].tax_id
	return invoices


def get_other_tax_warning(filters, settings, doctypes=("Sales Invoice", "Purchase Invoice")):
	"""Tax booked on accounts the settings do not know, such as those of an older tax template."""
	known = {settings.get(df.fieldname) for df in settings.meta.get("fields", {"options": "Account"})}
	known.update(
		frappe.get_all(
			"Tax Withholding Account",
			filters={"company": filters.company, "parenttype": "Tax Withholding Category"},
			pluck="account",
		)
	)
	found = {
		account
		for doctype in doctypes
		for invoice in get_invoices(doctype, filters)
		for account, amount in invoice.taxes.items()
		if flt(amount, 2) and account not in known
	}
	if found:
		found = frappe.get_all(
			"Account",
			filters={"name": ("in", list(found)), "account_type": "Tax"},
			pluck="name",
			order_by="name",
		)
	if not found:
		return None
	return _(
		"Not included: tax on {0}. If this is VAT, use the new tax templates from now on, and move the balance to the VAT accounts in Bangladesh Tax Settings with a journal."
	).format(frappe.bold(", ".join(frappe.utils.escape_html(d) for d in found)))


def get_value_by_rate(doctype, invoices, accounts):
	"""{(account, rate): [value, vat]} from the item lines. Lines without VAT are under (None, None)."""
	if not invoices:
		return {}
	names = [d.name for d in invoices]
	purchase = doctype == "Purchase Invoice"
	item = frappe.qb.DocType(f"{doctype} Item")
	detail = frappe.qb.DocType("Item Wise Tax Detail")
	tax = frappe.qb.DocType("Purchase Taxes and Charges" if purchase else "Sales Taxes and Charges")

	lines = {
		name: flt(value)
		for name, value in frappe.qb.from_(item)
		.select(item.name, item.base_net_amount)
		.where((item.parent.isin(names)) & (item.parenttype == doctype))
		.run()
	}
	totals, charged = defaultdict(lambda: [0, 0]), set()
	for line, account, rate, amount in (
		frappe.qb.from_(detail)
		.inner_join(tax)
		.on(tax.name == detail.tax_row)
		.select(detail.item_row, tax.account_head, detail.rate, detail.amount)
		.where(
			(detail.parent.isin(names)) & (detail.parenttype == doctype) & (tax.account_head.isin(accounts))
		)
		.run()
	):
		row = totals[account, flt(rate)]
		if (line, account) not in charged:
			row[0] += lines.get(line, 0)
			charged.add((line, account))
		row[1] += flt(amount)

	with_vat = {line for line, _account in charged}
	if rest := [value for name, value in lines.items() if name not in with_vat]:
		totals[None, None] = [sum(rest), 0]
	return totals


def validate_period(filters):
	filters = frappe._dict(filters or {})
	if not (filters.company and filters.from_date and filters.to_date):
		frappe.throw(_("Choose the company, From Date and To Date."))
	if filters.from_date > filters.to_date:
		frappe.throw(_("From Date cannot be after To Date."))
	return filters
