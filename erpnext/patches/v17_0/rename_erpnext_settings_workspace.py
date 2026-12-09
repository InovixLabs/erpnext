import frappe

OLD, NEW = "ERPNext Settings", "ClickNBalance Settings"


def execute():
	"""Rename the settings workspace before the model sync imports it under its new name."""
	for doctype in ("Workspace", "Workspace Sidebar", "Desktop Icon"):
		if frappe.db.exists(doctype, OLD) and not frappe.db.exists(doctype, NEW):
			frappe.rename_doc(doctype, OLD, NEW, force=True, show_alert=False)
