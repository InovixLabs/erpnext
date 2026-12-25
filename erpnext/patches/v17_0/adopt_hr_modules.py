import frappe
from frappe.installer import remove_from_installed_apps

from erpnext.hr_core import HR_MODULES


def execute():
	"""HR and Payroll are part of this app now. A site that had them from the separate app keeps its data."""
	if "hrms" not in frappe.get_installed_apps():
		return

	frappe.db.set_value("Module Def", {"name": ("in", HR_MODULES)}, "app_name", "erpnext")
	for doctype in ("Dock", "Desktop Icon", "Sidebar", "Workspace Sidebar", "Workspace"):
		if not frappe.db.has_column(doctype, "app"):
			continue
		if doctype in ("Dock", "Desktop Icon"):
			frappe.db.delete(doctype, {"app": "hrms", "standard": 1})
		frappe.db.set_value(doctype, {"app": "hrms"}, "app", "erpnext")
	remove_from_installed_apps("hrms")
	frappe.clear_cache()
