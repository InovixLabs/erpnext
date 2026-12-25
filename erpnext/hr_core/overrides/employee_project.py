# Copyright (c) 2022, Frappe Technologies Pvt. Ltd. and Contributors
# License: GNU General Public License v3. See license.txt

import frappe
from frappe.query_builder.functions import Coalesce, NullIf, Sum
from frappe.utils import flt

from erpnext.projects.doctype.project.project import Project


class EmployeeProject(Project):
	def calculate_gross_margin(self):
		expense_amount = (
			flt(self.total_costing_amount)
			# add expense claim amount
			+ flt(self.total_expense_claim)
			+ flt(self.total_purchase_cost)
			+ flt(self.get("total_consumed_material_cost", 0))
		)

		self.gross_margin = flt(self.total_billed_amount) - expense_amount
		if self.total_billed_amount:
			self.per_gross_margin = (self.gross_margin / flt(self.total_billed_amount)) * 100
		else:
			self.per_gross_margin = 0

	def update_costing(self):
		ExpenseClaim = frappe.qb.DocType("Expense Claim")
		ExpenseClaimDetail = frappe.qb.DocType("Expense Claim Detail")
		self.total_expense_claim = (
			frappe.qb.from_(ExpenseClaimDetail)
			.inner_join(ExpenseClaim)
			.on(ExpenseClaimDetail.parent == ExpenseClaim.name)
			.select(Sum(ExpenseClaimDetail.sanctioned_amount))
			.where(
				(ExpenseClaim.docstatus == 1)
				& (Coalesce(NullIf(ExpenseClaimDetail.project, ""), ExpenseClaim.project) == self.name)
			)
		).run()[0][0]

		super().update_costing()
