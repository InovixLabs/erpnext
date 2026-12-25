# Copyright (c) 2026, ClickNBalance and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.contacts.doctype.address.address import get_default_address
from frappe.model.document import Document
from frappe.utils import flt

from erpnext.regional.bangladesh.utils import get_settings

ISSUED = "Issued to Supplier"


class VATDeductionCertificate(Document):
	"""Mushak 6.6: issued to a supplier whose VAT we deducted, or received from a customer who deducted ours."""

	@property
	def is_issued(self):
		return self.certificate_type == ISSUED

	def validate(self):
		self.set_party()
		self.set_rows()
		self.total_vds = sum(flt(d.vds_amount) for d in self.items)

	def set_party(self):
		if self.is_issued:
			self.customer = None
			doctype, party = "Supplier", self.supplier
		else:
			self.supplier = None
			doctype, party = "Customer", self.customer

		details = frappe.db.get_value(
			doctype, party, [f"{doctype.lower()}_name as party_name", "bin_no"], as_dict=True
		)
		self.party_name = details.party_name
		self.party_bin = details.bin_no
		if address := get_default_address(doctype, party):
			row = frappe.db.get_value("Address", address, ["address_line1", "address_line2", "city"])
			self.party_address = ", ".join(filter(None, row))

	def set_rows(self):
		seen = set()
		doctype = "Purchase Invoice" if self.is_issued else "Sales Invoice"
		party_field = "supplier" if self.is_issued else "customer"

		for row in self.items:
			row.reference_doctype = doctype
			if row.invoice in seen:
				frappe.throw(_("Row #{0}: Invoice {1} is listed twice.").format(row.idx, row.invoice))
			seen.add(row.invoice)

			invoice = frappe.get_doc(doctype, row.invoice)
			if (
				invoice.docstatus != 1
				or invoice.company != self.company
				or invoice.get(party_field) != self.get(party_field)
			):
				frappe.throw(
					_("Row #{0}: {1} is not a submitted invoice of {2} in {3}.").format(
						row.idx, row.invoice, frappe.bold(self.party_name), self.company
					)
				)
			if invoice.vds_certificate and invoice.vds_certificate != self.name:
				frappe.throw(
					_("Row #{0}: {1} is already on certificate {2}.").format(
						row.idx, row.invoice, invoice.vds_certificate
					)
				)

			row.update(get_invoice_figures(invoice, self.company))
			if self.is_issued:
				row.vds_amount = flt(invoice.total_vds) * flt(invoice.conversion_rate)
			elif flt(row.vds_amount) <= 0 or flt(row.vds_amount) > flt(invoice.outstanding_amount):
				frappe.throw(
					_(
						"Row #{0}: VDS must be more than zero and not above the outstanding amount {1}."
					).format(row.idx, frappe.format(invoice.outstanding_amount, "Currency"))
				)

	def on_submit(self):
		for row in self.items:
			frappe.db.set_value(row.reference_doctype, row.invoice, "vds_certificate", self.name)
		if not self.is_issued:
			self.make_journal_entry()

	def on_cancel(self):
		for row in self.items:
			frappe.db.set_value(row.reference_doctype, row.invoice, "vds_certificate", None)
		if self.journal_entry:
			journal = frappe.get_doc("Journal Entry", self.journal_entry)
			if journal.docstatus == 1:
				journal.flags.ignore_permissions = True
				journal.cancel()

	def make_journal_entry(self):
		"""The customer paid less because they paid this VAT for us: move it from receivable to VDS Receivable."""
		settings = get_settings(self.company)
		if not settings or not settings.vds_receivable_account:
			frappe.throw(_("Set the VDS Receivable account in Bangladesh Tax Settings."))

		cost_center = frappe.get_cached_value("Company", self.company, "cost_center")
		journal = frappe.new_doc("Journal Entry")
		journal.update(
			{
				"company": self.company,
				"posting_date": self.posting_date,
				"voucher_type": "Journal Entry",
				"cheque_no": self.certificate_no,
				"cheque_date": self.posting_date,
				"user_remark": _("VDS certificate {0} from {1}").format(self.certificate_no, self.party_name),
			}
		)
		journal.append(
			"accounts",
			{
				"account": settings.vds_receivable_account,
				"debit_in_account_currency": self.total_vds,
				"cost_center": cost_center,
			},
		)
		for row in self.items:
			journal.append(
				"accounts",
				{
					"account": frappe.db.get_value("Sales Invoice", row.invoice, "debit_to"),
					"party_type": "Customer",
					"party": self.customer,
					"credit_in_account_currency": row.vds_amount,
					"reference_type": "Sales Invoice",
					"reference_name": row.invoice,
					"cost_center": cost_center,
				},
			)
		journal.flags.ignore_permissions = True
		journal.submit()
		self.db_set("journal_entry", journal.name)

	@frappe.whitelist()
	def fetch_invoices(self):
		"""Fill the table with invoices that still need a certificate."""
		self.check_permission("write" if not self.is_new() else "create")
		party_field = "supplier" if self.is_issued else "customer"
		if not (self.company and self.get(party_field)):
			frappe.throw(_("Choose the company and the party first."))

		doctype = "Purchase Invoice" if self.is_issued else "Sales Invoice"
		filters = [
			["docstatus", "=", 1],
			["company", "=", self.company],
			[party_field, "=", self.get(party_field)],
			["vds_certificate", "is", "not set"],
		]
		filters.append(["total_vds", ">", 0] if self.is_issued else ["outstanding_amount", ">", 0])
		if self.from_date:
			filters.append(["posting_date", ">=", self.from_date])
		if self.to_date:
			filters.append(["posting_date", "<=", self.to_date])

		self.set("items", [])
		for name in frappe.get_list(doctype, filters=filters, pluck="name", order_by="posting_date", limit=0):
			invoice = frappe.get_doc(doctype, name)
			figures = get_invoice_figures(invoice, self.company)
			if not self.is_issued and not figures["vat_amount"]:
				continue
			vds = (
				flt(invoice.total_vds) * flt(invoice.conversion_rate)
				if self.is_issued
				else figures["vat_amount"]
			)
			self.append(
				"items", {"reference_doctype": doctype, "invoice": name, "vds_amount": vds, **figures}
			)
		self.total_vds = sum(flt(d.vds_amount) for d in self.items)
		if not self.items:
			frappe.msgprint(_("No invoices are waiting for a certificate."), indicator="orange", alert=True)


def get_invoice_figures(invoice, company):
	settings = get_settings(company)
	accounts = {settings.input_vat_account, settings.output_vat_account, settings.non_claimable_vat_account}
	return {
		"invoice_date": invoice.posting_date,
		"mushak_63_no": invoice.get("mushak_63_no")
		or (invoice.name if invoice.doctype == "Sales Invoice" else None),
		"taxable_value": invoice.base_net_total,
		"vat_amount": sum(
			flt(d.base_tax_amount_after_discount_amount) for d in invoice.taxes if d.account_head in accounts
		),
	}
