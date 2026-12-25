import frappe

from erpnext.hr_core.overrides.company import set_default_hr_accounts, set_expense_claim_type_accounts
from erpnext.hr_core.setup import after_install


def execute():
	"""Set up HR and Payroll on a site that existed before they became part of this app."""
	# a site that used the separate app has all of this, and its own values in the settings
	if frappe.db.exists("Patch Log", {"patch": ("like", "hrms.patches%")}):
		return

	after_install()
	for company in frappe.get_all("Company", pluck="name"):
		set_accounts(company)
	frappe.clear_cache()


def set_accounts(company):
	"""What a new company gets when it is saved."""
	frappe.db.savepoint("hr_accounts")
	try:
		doc = frappe.get_doc("Company", company)
		set_default_hr_accounts(doc)
		set_expense_claim_type_accounts(doc)
	except Exception:
		# for example a chart of accounts that is managed by the parent company
		frappe.db.rollback(save_point="hr_accounts")
		frappe.log_error(title=f"Default HR accounts were not set for {company}")
