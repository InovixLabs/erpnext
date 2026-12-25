import frappe

from erpnext.setup.install import setup_error_guides_and_tracking


def execute():
	setup_error_guides_and_tracking()

	# only the fields and lists: accounts and templates are created when the user asks for them
	if frappe.db.exists("Company", {"country": "Bangladesh"}):
		from erpnext.regional.bangladesh.setup import setup

		setup()
