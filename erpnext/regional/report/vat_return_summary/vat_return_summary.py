# Copyright (c) 2026, ClickNBalance and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import add_days, flt, getdate

from erpnext.regional.bangladesh.vat import (
	get_invoices,
	get_other_tax_warning,
	get_required_settings,
	get_value_by_rate,
	validate_period,
)
from erpnext.regional.doctype.vat_adjustment.vat_adjustment import get_balance


def execute(filters=None):
	filters = validate_period(filters)
	settings = get_required_settings(filters.company)
	data, net = get_data(filters, settings)
	return get_columns(), data, get_message(filters, settings), None, get_summary(net)


def get_columns():
	currency = {"fieldtype": "Currency", "options": "Company:company:default_currency", "width": 180}
	return [
		{"fieldname": "description", "label": _("Description"), "fieldtype": "Data", "width": 430},
		{"fieldname": "value", "label": _("Value before VAT"), **currency},
		{"fieldname": "vat", "label": _("VAT"), **currency},
	]


def get_data(filters, settings):
	sales = get_invoices("Sales Invoice", filters)
	purchases = get_invoices("Purchase Invoice", filters)
	data = []

	output = add_part(
		data,
		_("Sales"),
		"Sales Invoice",
		sales,
		{settings.output_vat_account: _("Sales at {0}%")},
		_("Sales without VAT"),
	)
	claimable = add_part(
		data,
		_("Purchases"),
		"Purchase Invoice",
		purchases,
		{
			settings.input_vat_account: _("Purchases at {0}%, VAT claimable"),
			settings.non_claimable_vat_account: _("Purchases at {0}%, VAT not claimable"),
		},
		_("Purchases without VAT"),
		counted=settings.input_vat_account,
	)

	increases, decreases = get_adjustments(filters, settings, purchases)
	for title, rows in ((_("Increasing adjustments"), increases), (_("Decreasing adjustments"), decreases)):
		data.append({"description": title, "is_heading": 1, "indent": 0})
		data += [{"description": label, "vat": amount, "indent": 1} for label, amount in rows]

	net = flt(output + sum(d[1] for d in increases) - claimable - sum(d[1] for d in decreases), 2)
	data.append(
		{
			"description": _("Net VAT to pay") if net >= 0 else _("Credit to carry forward"),
			"vat": abs(net),
			"is_total": 1,
			"indent": 0,
		}
	)
	return data, net


def add_part(data, title, doctype, invoices, labels, without, counted=None):
	labels = {account: label for account, label in labels.items() if account}
	totals = get_value_by_rate(doctype, invoices, list(labels)) if labels else {}
	data.append({"description": title, "is_heading": 1, "indent": 0})
	total = 0
	for (account, rate), (value, vat) in sorted(
		totals.items(), key=lambda d: (list(labels).index(d[0][0]) if d[0][0] else 99, -(d[0][1] or 0))
	):
		data.append(
			{
				"description": labels[account].format(f"{rate:g}") if account else without,
				"value": value,
				"vat": vat,
				"indent": 1,
			}
		)
		if not counted or account == counted:
			total += vat
	data.append(
		{
			"description": _("Total output VAT") if not counted else _("Total input VAT to claim"),
			"vat": total,
			"indent": 1,
			"is_total": 1,
		}
	)
	return total


def get_adjustments(filters, settings, purchases):
	increases, decreases = [], []
	if settings.settle_vds_through_return:
		increases.append(
			(
				_("VDS deducted from suppliers"),
				-sum(flt(d.taxes.get(settings.vds_payable_account)) for d in purchases),
			)
		)

	received = frappe.get_all(
		"VAT Deduction Certificate",
		filters={
			"docstatus": 1,
			"company": filters.company,
			"certificate_type": "Received from Customer",
			"posting_date": ("between", [filters.from_date, filters.to_date]),
		},
		pluck="total_vds",
		limit=0,
	)
	decreases.append((_("VDS deducted by customers, with Mushak 6.6"), sum(map(flt, received))))

	names = frappe.get_all(
		"VAT Adjustment",
		filters={
			"docstatus": 1,
			"company": filters.company,
			"from_date": (">=", filters.from_date),
			"to_date": ("<=", filters.to_date),
		},
		pluck="name",
	)
	for row in (
		frappe.get_all(
			"VAT Adjustment Entry",
			filters={"parent": ("in", names)},
			fields=["direction", "reason", "amount"],
		)
		if names
		else []
	):
		target = increases if row.direction == "Increase VAT due" else decreases
		target.append((row.reason or _("Other adjustment"), flt(row.amount)))

	if settings.vat_current_account:
		opening = get_balance(
			filters.company, settings.vat_current_account, add_days(getdate(filters.from_date), -1)
		)
		decreases.append((_("Credit brought forward"), max(opening, 0)))
	return increases, decreases


def get_message(filters, settings):
	message = _(
		"These are the figures for Mushak 9.1, taken from submitted invoices, certificates and adjustments dated {0} to {1}. Check them against the form before you file."
	).format(frappe.format(filters.from_date, "Date"), frappe.format(filters.to_date, "Date"))
	warning = get_other_tax_warning(filters, settings)
	return f"{message}<br>{warning}" if warning else message


def get_summary(net):
	return [
		{
			"label": _("Net VAT to pay") if net >= 0 else _("Credit to carry forward"),
			"value": abs(net),
			"datatype": "Currency",
			"indicator": "Red" if net > 0 else "Green",
		}
	]
