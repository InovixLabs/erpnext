import frappe

from erpnext.setup.install import create_default_module_profiles


def execute():
	create_default_module_profiles()
	set_working_hours()

	frappe.db.set_value("Excel Import", {"import_type": "Vendors"}, "import_type", "Suppliers")
	frappe.db.set_value(
		"VAT Deduction Certificate",
		{"certificate_type": "Issued to Vendor"},
		"certificate_type",
		"Issued to Supplier",
	)
	if frappe.db.exists("VAT Registration Status", "Foreign Vendor"):
		frappe.rename_doc(
			"VAT Registration Status",
			"Foreign Vendor",
			"Foreign Supplier",
			merge=bool(frappe.db.exists("VAT Registration Status", "Foreign Supplier")),
			force=True,
			show_alert=False,
		)

	rename_error_guide()

	if frappe.db.exists("Custom Field", {"dt": "Supplier", "fieldname": "vat_status"}):
		from erpnext.regional.bangladesh.setup import make_custom_fields

		make_custom_fields()


def set_working_hours():
	"""New sites choose this in the setup wizard. Two timesheet reports stop with an error without it, and
	nothing else reads it."""
	if not frappe.db.get_single_value("HR Settings", "standard_working_hours"):
		frappe.db.set_single_value("HR Settings", "standard_working_hours", 8)


def rename_error_guide():
	"""Shipped guides are never overwritten, so the wording of the ones nobody edited is updated here."""
	for guide in frappe.get_all("Error Guide", {"is_standard": 1}, pluck="name"):
		doc = frappe.get_doc("Error Guide", guide)
		changed = {
			df.fieldname: supplier(doc.get(df.fieldname))
			for df in doc.meta.fields
			if df.fieldtype in ("Data", "Small Text", "Text", "Long Text", "Text Editor")
			and "endor" in (doc.get(df.fieldname) or "")
			and df.fieldname != "title"
		}
		if changed:
			frappe.db.set_value("Error Guide", guide, changed)
		if "endor" in guide and not frappe.db.exists("Error Guide", supplier(guide)):
			frappe.rename_doc("Error Guide", guide, supplier(guide), force=True, show_alert=False)


def supplier(text):
	return text.replace("Vendor", "Supplier").replace("vendor", "supplier") if text else text
