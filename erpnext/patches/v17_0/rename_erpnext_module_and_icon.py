import frappe

OLD_MODULE, NEW_MODULE = "ERPNext Integrations", "ClickNBalance Integrations"
OLD_ICON, NEW_ICON = "ERPNext", "ClickNBalance"


def execute():
	rename_module()
	if frappe.db.exists("Desktop Icon", OLD_ICON) and not frappe.db.exists("Desktop Icon", NEW_ICON):
		frappe.rename_doc("Desktop Icon", OLD_ICON, NEW_ICON, force=True, show_alert=False)


def rename_module():
	"""Frappe refuses to rename a standard Module Def, so add the new one, repoint every link, drop the old."""
	if not frappe.db.exists("Module Def", OLD_MODULE):
		return

	if not frappe.db.exists("Module Def", NEW_MODULE):
		module = frappe.get_doc("Module Def", OLD_MODULE).as_dict()
		module.update(name=NEW_MODULE, module_name=NEW_MODULE)
		frappe.get_doc(module).db_insert()

	link_fields = frappe.get_all(
		"DocField", filters={"fieldtype": "Link", "options": "Module Def"}, fields=["parent", "fieldname"]
	) + frappe.get_all(
		"Custom Field", filters={"fieldtype": "Link", "options": "Module Def"}, fields=["dt as parent", "fieldname"]
	)
	for field in link_fields + [frappe._dict(parent="Block Module", fieldname="module")]:
		meta = frappe.get_meta(field.parent)
		if meta.issingle or meta.is_virtual or not frappe.db.table_exists(field.parent):
			continue
		frappe.db.set_value(
			field.parent, {field.fieldname: OLD_MODULE}, field.fieldname, NEW_MODULE, update_modified=False
		)

	frappe.db.delete("Module Def", OLD_MODULE)
	frappe.clear_cache()
