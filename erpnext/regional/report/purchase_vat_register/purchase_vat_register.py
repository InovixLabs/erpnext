# Copyright (c) 2026, ClickNBalance and contributors
# For license information, please see license.txt

from frappe import _
from frappe.utils import add_days, flt

from erpnext.regional.bangladesh.vat import (
	get_invoices,
	get_other_tax_warning,
	get_required_settings,
	validate_period,
)


def execute(filters=None):
	filters = validate_period(filters)
	settings = get_required_settings(filters.company)
	return (
		get_columns(),
		get_data(filters, settings),
		get_other_tax_warning(filters, settings, ("Purchase Invoice",)),
	)


def get_data(filters, settings):
	data = []
	for invoice in get_invoices("Purchase Invoice", filters):
		taxes = invoice.taxes
		invoice.update(
			{
				"claimable_vat": taxes.get(settings.input_vat_account, 0),
				"non_claimable_vat": taxes.get(settings.non_claimable_vat_account, 0),
				"vds": -flt(taxes.get(settings.vds_payable_account, 0)),
			}
		)
		if invoice.vds and not invoice.vds_certificate:
			invoice.certificate_due = add_days(invoice.posting_date, settings.certificate_days or 0)
		invoice.pop("taxes")
		data.append(invoice)
	return data


def get_columns():
	currency = {"fieldtype": "Currency", "options": "Company:company:default_currency", "width": 130}
	return [
		{"fieldname": "posting_date", "label": _("Date"), "fieldtype": "Date", "width": 125},
		{
			"fieldname": "name",
			"label": _("Invoice"),
			"fieldtype": "Link",
			"options": "Purchase Invoice",
			"width": 200,
		},
		{
			"fieldname": "bill_no",
			"label": _("Supplier Bill No"),
			"fieldtype": "Data",
			"width": 135,
			"align": "left",
		},
		{
			"fieldname": "mushak_63_no",
			"label": _("Mushak 6.3 No"),
			"fieldtype": "Data",
			"width": 135,
			"align": "left",
		},
		{"fieldname": "mushak_63_date", "label": _("Mushak 6.3 Date"), "fieldtype": "Date", "width": 145},
		{"fieldname": "party_name", "label": _("Supplier"), "fieldtype": "Data", "width": 190},
		{"fieldname": "bin_no", "label": _("BIN"), "fieldtype": "Data", "width": 145, "align": "left"},
		{"fieldname": "base_net_total", "label": _("Value before VAT"), **currency},
		{"fieldname": "claimable_vat", "label": _("VAT Claimable"), **currency},
		{"fieldname": "non_claimable_vat", "label": _("VAT and SD Not Claimable"), **currency},
		{"fieldname": "vds", "label": _("VDS Deducted"), **currency},
		{"fieldname": "base_grand_total", "label": _("Payable to Supplier"), **currency},
		{
			"fieldname": "vds_certificate",
			"label": _("Mushak 6.6"),
			"fieldtype": "Link",
			"options": "VAT Deduction Certificate",
			"width": 160,
		},
		{"fieldname": "certificate_due", "label": _("Mushak 6.6 Due"), "fieldtype": "Date", "width": 120},
	]
