import frappe


def set_menu_of_role_profile(doc, method=None):
	"""Give a user the menu of their role profile when the role profile is chosen (`User` hook).

	The two share a name (see `create_default_module_profiles`). A menu the administrator chose is kept,
	and one that is cleared afterwards stays cleared.
	"""
	if doc.module_profile or doc.block_modules or len(doc.role_profiles) != 1:
		return

	profile = doc.role_profiles[0].role_profile
	before = doc.get_doc_before_save()
	if before and [row.role_profile for row in before.role_profiles] == [profile]:
		return

	if frappe.db.exists("Module Profile", profile):
		doc.module_profile = profile
