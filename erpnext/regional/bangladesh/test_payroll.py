# Copyright (c) 2026, ClickNBalance and contributors
# For license information, please see license.txt

import unittest

import frappe

from erpnext.regional.bangladesh.payroll import apply_salary_exemption, is_payroll_installed, setup_payroll
from erpnext.regional.bangladesh.test_bangladesh import COMPANY, BangladeshTestCase, make_company


@unittest.skipUnless(is_payroll_installed(), "The HR app is not installed")
class TestPayroll(BangladeshTestCase):
	def test_setup_and_tax(self):
		created = setup_payroll(COMPANY)
		self.assertEqual(len([d for d in created if d[0] == "Income Tax Slab"]), 4)
		self.assertEqual(setup_payroll(COMPANY), [])

		slab = frappe.get_doc("Income Tax Slab", "Salary Tax - General 2026-27 - _TBD")
		for salary, tax in ((600000, 0), (660000, 5000), (1200000, 45000), (3000000, 415000)):
			self.assertAlmostEqual(apply_salary_exemption(0, salary, slab, {}, {})[0], tax, delta=1)

		# without the exemption the tax of the slabs is kept, apart from the minimum
		slab.salary_exemption_percent = 0
		self.assertEqual(apply_salary_exemption(7000, 1200000, slab, {}, {}), (7000, 0))

	def test_setup_completes_an_older_chart(self):
		company = make_company("Standard", name="_Test BD Old Chart", abbr="_TOC").name
		setup_payroll(company)
		for component in ("Basic Salary", "Festival Bonus", "Provident Fund (Employee)", "Salary Tax"):
			self.assertTrue(
				frappe.db.exists("Salary Component Account", {"parent": component, "company": company}),
				component,
			)
		employer = {"parent": "Provident Fund (Employer)", "company": company}
		self.assertTrue(frappe.db.get_value("Salary Component Account", employer, "liability_account"))
