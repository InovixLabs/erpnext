# Copyright (c) 2026, ClickNBalance and contributors
# For license information, please see license.txt

from itertools import pairwise

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate


class VDSService(Document):
	def validate(self):
		rows = sorted(self.rates, key=lambda d: getdate(d.from_date))
		for row in rows:
			if row.to_date and getdate(row.to_date) < getdate(row.from_date):
				frappe.throw(_("Row #{0}: To Date cannot be before From Date.").format(row.idx))

		for previous, row in pairwise(rows):
			if not previous.to_date or getdate(previous.to_date) >= getdate(row.from_date):
				frappe.throw(
					_("The rates in rows {0} and {1} overlap. Set a To Date on row {0} before {2}.").format(
						previous.idx, row.idx, frappe.format(row.from_date, "Date")
					),
					title=_("Dates Overlap"),
				)
