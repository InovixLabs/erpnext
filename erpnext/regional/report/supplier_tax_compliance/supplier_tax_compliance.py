# Copyright (c) 2026, ClickNBalance and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import getdate

from erpnext.regional.bangladesh.utils import has_valid_psr


def execute(filters=None):
	if not frappe.get_meta("Supplier").has_field("bin_no"):
		frappe.throw(_("Set up Bangladesh taxes first, from Bangladesh Tax Settings."))
	return get_columns(), get_data(frappe._dict(filters or {}))


def get_data(filters):
	conditions = {"disabled": 0}
	for field in ("supplier_group", "vat_status"):
		if filters.get(field):
			conditions[field] = filters.get(field)

	vendors = frappe.get_list(
		"Supplier",
		filters=conditions,
		fields=[
			"name",
			"supplier_name",
			"supplier_group",
			"tax_id",
			"bin_no",
			"vat_status",
			"psr_available",
			"psr_tax_year",
			"psr_valid_till",
			"tax_withholding_category",
		],
		order_by="supplier_name",
		limit=0,
	)
	documents = {}
	for row in frappe.get_all(
		"Party Tax Document",
		filters={"parenttype": "Supplier"},
		fields=["parent", "document_type", "expiry_date", "attachment"],
		limit=0,
	):
		documents.setdefault(row.parent, []).append(row)
	required = frappe.get_all("Tax Document Type", filters={"is_required": 1}, pluck="name")
	needs_bin = set(frappe.get_all("VAT Registration Status", filters={"requires_bin": 1}, pluck="name"))

	data = []
	for vendor in vendors:
		problems = get_problems(vendor, documents.get(vendor.name, []), required, needs_bin)
		if filters.only_problems and not problems:
			continue
		vendor.documents = len(documents.get(vendor.name, []))
		vendor.problems = "; ".join(problems)
		vendor.status = _("Needs attention") if problems else _("Complete")
		data.append(vendor)
	return data


def get_problems(vendor, documents, required, needs_bin):
	problems = []
	if not vendor.tax_id:
		problems.append(_("TIN missing"))
	if not vendor.vat_status:
		problems.append(_("Tax Status missing"))
	elif vendor.vat_status in needs_bin and not vendor.bin_no:
		problems.append(_("BIN missing"))
	if vendor.psr_available != "Yes":
		problems.append(_("PSR missing"))
	elif not has_valid_psr(vendor):
		problems.append(_("PSR expired"))

	attached = {d.document_type for d in documents if d.attachment}
	problems += [_("{0} not attached").format(name) for name in required if name not in attached]
	problems += [
		_("{0} expired").format(d.document_type)
		for d in documents
		if d.expiry_date and getdate(d.expiry_date) < getdate()
	]
	return problems


def get_columns():
	return [
		{
			"fieldname": "name",
			"label": _("Supplier ID"),
			"fieldtype": "Link",
			"options": "Supplier",
			"width": 170,
		},
		{"fieldname": "supplier_name", "label": _("Supplier Name"), "fieldtype": "Data", "width": 190},
		{"fieldname": "status", "label": _("Status"), "fieldtype": "Data", "width": 145},
		{"fieldname": "problems", "label": _("What is missing"), "fieldtype": "Data", "width": 330},
		{"fieldname": "tax_id", "label": _("TIN"), "fieldtype": "Data", "width": 130, "align": "left"},
		{"fieldname": "bin_no", "label": _("BIN"), "fieldtype": "Data", "width": 145, "align": "left"},
		{"fieldname": "vat_status", "label": _("Tax Status"), "fieldtype": "Data", "width": 130},
		{"fieldname": "psr_available", "label": _("PSR"), "fieldtype": "Data", "width": 70},
		{"fieldname": "psr_valid_till", "label": _("PSR Valid Till"), "fieldtype": "Date", "width": 130},
		{"fieldname": "documents", "label": _("Documents"), "fieldtype": "Int", "width": 100},
	]
