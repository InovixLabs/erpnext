# Copyright (c) 2026, ClickNBalance and contributors
# For license information, please see license.txt

"""Bangladesh payroll, used only when the HR app is installed. All amounts are starting values from
data/payroll.json; the salary structure and the tax slabs are created as drafts, to be reviewed and submitted."""

import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils import flt


def is_payroll_installed():
	return "hrms" in frappe.get_installed_apps()


def apply_salary_exemption(tax_amount, annual_taxable_earning, tax_slab, eval_globals, eval_locals):
	"""Overrides hrms' surcharge step: part of the salary is exempt, and there can be a minimum tax."""
	percent = flt(tax_slab.get("salary_exemption_percent"))
	if percent:
		from hrms.payroll.doctype.income_tax_slab.income_tax_slab import calculate_base_tax_from_tax_slabs

		exempt = annual_taxable_earning * percent / 100
		if limit := flt(tax_slab.get("salary_exemption_limit")):
			exempt = min(exempt, limit)
		tax_amount = calculate_base_tax_from_tax_slabs(
			annual_taxable_earning - exempt, tax_slab, eval_globals, eval_locals
		)

	if tax_amount > 0:
		tax_amount = max(tax_amount, flt(tax_slab.get("minimum_tax")))
	return tax_amount, 0


def setup_payroll(company):
	"""Create what is missing and return [(doctype, name)]. Existing records are not changed."""
	from erpnext.regional.bangladesh.setup import load

	if not is_payroll_installed():
		frappe.throw(_("Install the HR and payroll app first."))

	make_payroll_fields()
	set_payroll_account(company)
	data = load("payroll")
	return [
		*create_accounts(company, data["components"]),
		*create_components(company, data["components"]),
		*create_payroll_period(company, data["period"]),
		*create_tax_slabs(company, data),
		*create_salary_structure(company, data),
		*assign_holiday_list(company),
	]


def set_payroll_account(company):
	"""Payroll needs a default account of type Payable. The charts leave the type empty, so that it is not
	picked as the vendors' default account."""
	account = frappe.db.get_value("Company", company, "default_payroll_payable_account")
	if not account:
		account = frappe.db.get_value(
			"Account", {"company": company, "account_name": "Payroll Payable", "is_group": 0}
		)
		frappe.db.set_value("Company", company, "default_payroll_payable_account", account)

	if account and not frappe.db.exists("GL Entry", {"account": account}):
		doc = frappe.get_doc("Account", account)
		if not doc.account_type:
			doc.account_type = "Payable"
			doc.save(ignore_permissions=True)


def make_payroll_fields():
	create_custom_fields(
		{
			"Income Tax Slab": [
				dict(
					fieldname="salary_exemption_percent",
					label="Salary Exempt from Tax (%)",
					fieldtype="Percent",
					precision="4",
					insert_after="standard_tax_exemption_amount",
					description="Part of the yearly salary that is not taxed, for example one third",
				),
				dict(
					fieldname="salary_exemption_limit",
					label="Most That Can Be Exempt",
					fieldtype="Currency",
					options="currency",
					insert_after="salary_exemption_percent",
					depends_on="salary_exemption_percent",
				),
				dict(
					fieldname="minimum_tax",
					label="Minimum Tax",
					fieldtype="Currency",
					options="currency",
					insert_after="salary_exemption_limit",
					description="Applies when there is any tax to pay",
				),
			]
		},
		ignore_validate=True,
	)


def create_accounts(company, components):
	"""Add the payroll accounts that the company's chart does not have, as charts made earlier lack them."""
	needed = {}
	for row in components:
		root_type = "Liability" if row["type"] == "Deduction" else "Expense"
		needed.setdefault(row["account"], root_type)
		if row.get("liability_account"):
			needed.setdefault(row["liability_account"], "Liability")

	created = []
	for account_name, root_type in needed.items():
		if frappe.db.exists("Account", {"company": company, "account_name": account_name, "is_group": 0}):
			continue
		doc = frappe.get_doc(
			{
				"doctype": "Account",
				"company": company,
				"account_name": account_name,
				"parent_account": get_parent_account(company, root_type),
			}
		).insert(ignore_permissions=True)
		created.append(("Account", doc.name))
	return created


def get_parent_account(company, root_type):
	names = (
		("Employee Costs", "Indirect Expenses")
		if root_type == "Expense"
		else ("Current Liabilities", "Accounts Payable")
	)
	group = {"company": company, "root_type": root_type, "is_group": 1}
	for name in names:
		if parent := frappe.db.get_value("Account", {**group, "account_name": name}):
			return parent
	return frappe.db.get_value("Account", group, order_by="lft asc")


def assign_holiday_list(company):
	"""The HR app ignores the company's default holiday list until it is assigned."""
	holiday_list = frappe.db.get_value("Company", company, "default_holiday_list")
	if not holiday_list or not frappe.db.exists("DocType", "Holiday List Assignment"):
		return []
	if frappe.db.exists("Holiday List Assignment", {"assigned_to": company, "docstatus": 1}):
		return []
	doc = frappe.get_doc(
		{
			"doctype": "Holiday List Assignment",
			"applicable_for": "Company",
			"assigned_to": company,
			"holiday_list": holiday_list,
			"from_date": frappe.db.get_value("Holiday List", holiday_list, "from_date"),
		}
	)
	doc.flags.ignore_permissions = True
	doc.submit()
	return [("Holiday List Assignment", doc.name)]


def create_components(company, components):
	def find_account(account_name):
		if account_name:
			return frappe.db.get_value(
				"Account", {"company": company, "account_name": account_name, "is_group": 0}
			)

	created = []
	for row in components:
		row = dict(row)
		account = find_account(row.pop("account"))
		liability = find_account(row.pop("liability_account", None))
		name = row["salary_component"]
		if frappe.db.exists("Salary Component", name):
			doc = frappe.get_doc("Salary Component", name)
			if not account or any(d.company == company for d in doc.accounts):
				continue
		else:
			doc = frappe.get_doc({"doctype": "Salary Component", **row})
		if account:
			doc.append("accounts", {"company": company, "account": account, "liability_account": liability})
		doc.save(ignore_permissions=True)
		created.append(("Salary Component", doc.name))
	return created


def create_payroll_period(company, period):
	if frappe.db.exists(
		"Payroll Period",
		{
			"company": company,
			"start_date": ("<=", period["end_date"]),
			"end_date": (">=", period["start_date"]),
		},
	):
		return []
	doc = frappe.new_doc("Payroll Period")
	doc.name = f"{period['name']} - {frappe.get_cached_value('Company', company, 'abbr')}"
	doc.update({"company": company, "start_date": period["start_date"], "end_date": period["end_date"]})
	doc.insert(ignore_permissions=True)
	return [("Payroll Period", doc.name)]


def create_tax_slabs(company, data):
	created = []
	abbr = frappe.get_cached_value("Company", company, "abbr")
	for title, tax_free in data["tax_free_limits"].items():
		name = f"{title} {data['period']['name']} - {abbr}"
		if frappe.db.exists("Income Tax Slab", name):
			continue
		doc = frappe.new_doc("Income Tax Slab")
		doc.name = name
		doc.update(
			{
				"company": company,
				"currency": "BDT",
				"effective_from": data["period"]["start_date"],
				"allow_tax_exemption": 1,
				**data["salary_exemption"],
			}
		)
		start = 0
		for width, percent in [(tax_free, 0), *data["tax_bands"]]:
			end = start + width if width else 0
			doc.append(
				"slabs",
				{"from_amount": start + 1 if start else 0, "to_amount": end, "percent_deduction": percent},
			)
			start = end
		doc.insert(ignore_permissions=True)
		created.append(("Income Tax Slab", doc.name))
	return created


def create_salary_structure(company, data):
	name = f"{data['structure']['name']} - {frappe.get_cached_value('Company', company, 'abbr')}"
	if frappe.db.exists("Salary Structure", name):
		return []
	doc = frappe.new_doc("Salary Structure")
	doc.name = name
	doc.update({"company": company, "currency": "BDT", "payroll_frequency": "Monthly", "is_active": "Yes"})
	for table in ("earnings", "deductions", "employer_contributions"):
		for component, formula in data["structure"][table].items():
			abbr = frappe.db.get_value("Salary Component", component, "salary_component_abbr")
			doc.append(
				table,
				{
					"salary_component": component,
					"abbr": abbr,
					"amount_based_on_formula": 1 if formula else 0,
					"formula": formula,
				},
			)
	doc.insert(ignore_permissions=True)
	return [("Salary Structure", doc.name)]


@frappe.whitelist(methods=["POST"])
def setup_company_payroll(company: str):
	frappe.has_permission("Bangladesh Tax Settings", "write", throw=True)
	frappe.has_permission("Company", doc=company, throw=True)
	return [{"doctype": doctype, "name": name} for doctype, name in setup_payroll(company)]
