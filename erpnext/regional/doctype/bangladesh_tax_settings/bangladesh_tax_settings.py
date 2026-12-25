# Copyright (c) 2026, ClickNBalance and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class BangladeshTaxSettings(Document):
	def validate(self):
		self.validate_accounts()
		if self.use_psr_rule and not (self.psr_available_group and self.psr_missing_group):
			frappe.throw(_("Choose both PSR groups, or turn off the PSR rule."))
		if self.psr_available_group and self.psr_available_group == self.psr_missing_group:
			frappe.throw(_("The two PSR groups must be different."))

	def validate_accounts(self):
		used = {}
		for df in self.meta.get("fields", {"options": "Account"}):
			account = self.get(df.fieldname)
			if not account:
				continue
			details = frappe.get_cached_value("Account", account, ["company", "is_group"], as_dict=True)
			if details.company != self.company or details.is_group:
				frappe.throw(
					_("{0}: choose a ledger account of {1}.").format(
						frappe.bold(_(df.label)), frappe.bold(self.company)
					)
				)
			if account in used:
				frappe.throw(
					_(
						"{0} and {1} use the same account {2}. Each needs its own, so that they can be reported apart."
					).format(frappe.bold(_(used[account])), frappe.bold(_(df.label)), frappe.bold(account))
				)
			used[account] = df.label

	@frappe.whitelist()
	def create_tax_setup(self, profile: str | None = None):
		"""Create the missing accounts, tax templates and TDS categories."""
		from erpnext.regional.bangladesh.setup import setup_company_taxes

		self.check_permission("write")
		created = setup_company_taxes(self.company, profile or self.business_tax_profile)
		return [{"doctype": doctype, "name": name} for doctype, name in created]


@frappe.whitelist(methods=["POST"])
def setup_for_company(company: str, profile: str | None = None):
	"""First setup for a company that was created before Bangladesh Tax Settings existed."""
	from erpnext.regional.bangladesh.setup import setup, setup_company_taxes

	frappe.has_permission("Bangladesh Tax Settings", "create", throw=True)
	frappe.has_permission("Company", doc=company, throw=True)
	setup()
	setup_company_taxes(company, profile)
	return company


@frappe.whitelist(methods=["POST"])
def recalculate_psr_missing_rates(company: str, from_date: str):
	"""Rewrite the PSR Missing rate of every rate row that starts on or after a date."""
	settings = frappe.get_doc("Bangladesh Tax Settings", company)
	settings.check_permission("write")

	changed = 0
	for name in frappe.get_all(
		"Tax Withholding Account",
		{"company": company, "parenttype": "Tax Withholding Category"},
		pluck="parent",
	):
		category = frappe.get_doc("Tax Withholding Category", name)
		category.check_permission("write")
		normal = {
			(row.from_date, row.to_date): row.tax_withholding_rate
			for row in category.rates
			if row.tax_withholding_group == settings.psr_available_group
		}
		dirty = False
		for row in category.rates:
			if row.tax_withholding_group != settings.psr_missing_group or str(row.from_date) < from_date:
				continue
			base = normal.get((row.from_date, row.to_date))
			if base is None:
				continue
			rate = flt(base) * (1 + flt(settings.psr_missing_surcharge) / 100)
			if flt(row.tax_withholding_rate) != rate:
				row.tax_withholding_rate = rate
				dirty = True
		if dirty:
			category.save()
			changed += 1
	return changed
