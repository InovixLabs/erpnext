# Copyright (c) 2026, ClickNBalance and contributors
# For license information, please see license.txt

"""Who changed what, and when, read from the versions the framework keeps."""

import json

import frappe
from frappe import _
from frappe.model import no_value_fields
from frappe.utils import add_days, cstr, getdate

LIMIT = 5000


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not (filters.from_date and filters.to_date):
		frappe.throw(_("Choose the From Date and To Date."))
	return get_columns(), get_data(filters)


def get_columns():
	return [
		{"fieldname": "changed_on", "label": _("Date and Time"), "fieldtype": "Datetime", "width": 190},
		{"fieldname": "user", "label": _("Changed By"), "fieldtype": "Link", "options": "User", "width": 190},
		{"fieldname": "action", "label": _("Action"), "fieldtype": "Data", "width": 110},
		{
			"fieldname": "ref_doctype",
			"label": _("Record Type"),
			"fieldtype": "Link",
			"options": "DocType",
			"width": 140,
		},
		{
			"fieldname": "docname",
			"label": _("Record"),
			"fieldtype": "Dynamic Link",
			"options": "ref_doctype",
			"width": 200,
		},
		{"fieldname": "field", "label": _("Field"), "fieldtype": "Data", "width": 190},
		{
			"fieldname": "old_value",
			"label": _("Old Value"),
			"fieldtype": "Data",
			"width": 210,
			"align": "left",
		},
		{
			"fieldname": "new_value",
			"label": _("New Value"),
			"fieldtype": "Data",
			"width": 210,
			"align": "left",
		},
	]


def get_data(filters):
	conditions = {
		"creation": ("between", [getdate(filters.from_date), add_days(getdate(filters.to_date), 1)])
	}
	if filters.user:
		conditions["owner"] = filters.user
	if filters.docname:
		conditions["docname"] = filters.docname

	allowed = get_readable_doctypes(filters)
	if not allowed:
		return []

	versions = frappe.get_all(
		"Version",
		filters={**conditions, "ref_doctype": ("in", allowed)},
		fields=["owner", "creation", "ref_doctype", "docname", "data"],
		order_by="creation desc",
		limit=LIMIT,
	)
	visible = get_visible_documents(versions)

	data = []
	for version in versions:
		if version.docname in visible[version.ref_doctype]:
			data += get_rows(version)
	data += get_deleted(filters, conditions, allowed)
	if filters.field:
		data = [row for row in data if filters.field.lower() in cstr(row["field"]).lower()]
	if len(versions) == LIMIT:
		frappe.msgprint(
			_("Only the latest {0} changes are shown. Choose a shorter period to see the rest.").format(
				LIMIT
			),
			alert=True,
		)
	return sorted(data, key=lambda d: d["changed_on"], reverse=True)


def get_readable_doctypes(filters):
	if filters.ref_doctype:
		frappe.has_permission(filters.ref_doctype, "read", throw=True)
		return [filters.ref_doctype]
	return [
		doctype
		for doctype in frappe.get_all("Version", distinct=True, pluck="ref_doctype", order_by=None)
		if frappe.db.exists("DocType", doctype) and frappe.has_permission(doctype, "read")
	]


def get_visible_documents(versions):
	"""Names of the documents this user may open, so user permissions apply here too."""
	names = {}
	for version in versions:
		names.setdefault(version.ref_doctype, set()).add(version.docname)
	return {
		doctype: {doctype}
		if frappe.get_meta(doctype).issingle
		else set(frappe.get_list(doctype, filters={"name": ("in", list(docnames))}, pluck="name", limit=0))
		for doctype, docnames in names.items()
	}


def get_rows(version):
	change = json.loads(version.data or "{}")
	meta = frappe.get_meta(version.ref_doctype)
	base = {
		"changed_on": version.creation,
		"user": version.owner,
		"ref_doctype": version.ref_doctype,
		"docname": version.docname,
	}
	rows = []

	for fieldname, old, new in change.get("changed") or []:
		if fieldname == "docstatus":
			action = {1: _("Submitted"), 2: _("Cancelled")}.get(frappe.utils.cint(new), _("Changed"))
			rows.append({**base, "action": action, "field": "", "old_value": "", "new_value": ""})
		elif label := get_label(meta, fieldname):
			rows.append({**base, "action": _("Changed"), "field": label, **values(meta, fieldname, old, new)})

	for table, index, _name, changes in change.get("row_changed") or []:
		child = get_child_meta(meta, table)
		if not child:
			continue
		for fieldname, old, new in changes:
			if label := get_label(child, fieldname):
				field = _("{0}, row {1}: {2}").format(
					get_label(meta, table), frappe.utils.cint(index) + 1, label
				)
				rows.append(
					{**base, "action": _("Changed"), "field": field, **values(child, fieldname, old, new)}
				)

	for key, action in (("added", _("Row Added")), ("removed", _("Row Removed"))):
		for table, row in change.get(key) or []:
			child = get_child_meta(meta, table)
			if not child:
				continue
			field = _("{0}, row {1}").format(get_label(meta, table), row.get("idx") or "")
			column = "new_value" if key == "added" else "old_value"
			rows.append(
				{
					**base,
					"action": action,
					"field": field,
					"old_value": "",
					"new_value": "",
					column: describe(child, row),
				}
			)
	return rows


def get_label(meta, fieldname):
	"""The field's label, or None when it is hidden from this user."""
	df = meta.get_field(fieldname)
	if not df:
		return None
	if df.permlevel and df.permlevel not in meta.get_permlevel_access("read"):
		return None
	return _(df.label or fieldname)


def get_child_meta(meta, table):
	df = meta.get_field(table)
	return frappe.get_meta(df.options) if df and get_label(meta, table) else None


def values(meta, fieldname, old, new):
	if meta.get_field(fieldname).fieldtype == "Password":
		old = new = "********"
	return {"old_value": cstr(old), "new_value": cstr(new)}


def describe(meta, row):
	"""The filled list-view columns of a table row, in one line."""
	parts = []
	for df in meta.fields:
		if (
			df.in_list_view
			and df.fieldtype not in no_value_fields
			and df.fieldtype != "Password"
			and row.get(df.fieldname)
		):
			parts.append(f"{_(df.label)}: {row[df.fieldname]}")
	return ", ".join(parts)


def get_deleted(filters, conditions, allowed):
	deleted = {k: v for k, v in conditions.items() if k in ("creation", "owner")}
	if filters.docname:
		deleted["deleted_name"] = filters.docname
	# a deleted record can no longer be checked against user permissions, so only full readers see it
	doctypes = [d for d in allowed if not frappe.permissions.get_user_permissions(frappe.session.user)]
	return [
		{
			"changed_on": row.creation,
			"user": row.owner,
			"action": _("Deleted"),
			"ref_doctype": row.deleted_doctype,
			"docname": row.deleted_name,
			"field": "",
			"old_value": "",
			"new_value": "",
		}
		for row in frappe.get_all(
			"Deleted Document",
			filters={**deleted, "deleted_doctype": ("in", doctypes)},
			fields=["creation", "owner", "deleted_doctype", "deleted_name"],
			limit=LIMIT,
		)
	]
