import frappe

# The module pages and sidebars that have a new name. The other HR, CRM and Quality sidebars became
# folders of these, and the model sync removes them because their files are gone.
NEW_NAMES = {
	"Workspace": {
		"Accounting": "Accounts",
		"Selling": "Sales",
		"Buying": "Purchases",
		"HR Setup": "Employees",
		"ClickNBalance Settings": "Settings",
	},
	"Sidebar": {
		"Selling": "Sales",
		"Buying": "Purchases",
		"HR Setup": "Employees",
		"Setup": "Settings",
	},
	"Report": {"Vendor Tax Compliance": "Supplier Tax Compliance"},
}


def execute():
	"""Rename before the model sync imports the records under their new names, so that whatever a site
	or a user keeps about them (a default page, an arranged dock) follows."""
	for doctype, names in NEW_NAMES.items():
		for old, new in names.items():
			if frappe.db.exists(doctype, old) and not frappe.db.exists(doctype, new):
				frappe.rename_doc(doctype, old, new, force=True, show_alert=False)
