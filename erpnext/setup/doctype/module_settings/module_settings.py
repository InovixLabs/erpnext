# Copyright (c) 2026, Inovix Labs and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class ModuleSettings(Document):
	"""The switches of the modules. `erpnext.setup.module_switches` says what each one covers."""

	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		accounts: DF.Check
		assets: DF.Check
		crm: DF.Check
		employees: DF.Check
		expenses: DF.Check
		hiring: DF.Check
		manufacturing: DF.Check
		payroll: DF.Check
		performance: DF.Check
		point_of_sale: DF.Check
		projects: DF.Check
		purchases: DF.Check
		quality: DF.Check
		sales: DF.Check
		stock: DF.Check
		subcontracting: DF.Check
		support: DF.Check
		training: DF.Check
	# end: auto-generated types

	def on_update(self):
		# the menu and the search lists of every user are cached
		frappe.clear_cache()
