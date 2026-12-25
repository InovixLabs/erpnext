# Copyright (c) 2026, ClickNBalance and contributors
# For license information, please see license.txt

from frappe import _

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
		get_other_tax_warning(filters, settings, ("Sales Invoice",)),
	)


def get_data(filters, settings):
	data = []
	for invoice in get_invoices("Sales Invoice", filters):
		taxes = invoice.taxes
		invoice.update(
			{
				"supplementary_duty": taxes.get(settings.sd_payable_account, 0),
				"output_vat": taxes.get(settings.output_vat_account, 0),
			}
		)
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
			"options": "Sales Invoice",
			"width": 200,
		},
		{"fieldname": "party_name", "label": _("Customer"), "fieldtype": "Data", "width": 190},
		{"fieldname": "bin_no", "label": _("BIN"), "fieldtype": "Data", "width": 145, "align": "left"},
		{"fieldname": "base_net_total", "label": _("Value before VAT"), **currency},
		{"fieldname": "supplementary_duty", "label": _("Supplementary Duty"), **currency},
		{"fieldname": "output_vat", "label": _("Output VAT"), **currency},
		{"fieldname": "base_grand_total", "label": _("Invoice Total"), **currency},
		{
			"fieldname": "vds_certificate",
			"label": _("Customer's Mushak 6.6"),
			"fieldtype": "Link",
			"options": "VAT Deduction Certificate",
			"width": 160,
		},
	]
