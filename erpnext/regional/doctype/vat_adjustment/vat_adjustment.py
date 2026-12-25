# Copyright (c) 2026, ClickNBalance and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.query_builder.functions import Sum
from frappe.utils import add_days, add_months, flt, get_last_day, getdate

from erpnext.regional.bangladesh.utils import get_settings

INCREASE = "Increase VAT due"


class VATAdjustment(Document):
	"""Clears the VAT accounts at the end of a period into the VAT Current Account."""

	def validate(self):
		if getdate(self.from_date) > getdate(self.to_date):
			frappe.throw(_("From Date cannot be after To Date."))
		self.validate_overlap()
		self.set_balances()

	def validate_overlap(self):
		other = frappe.db.get_value(
			"VAT Adjustment",
			{
				"company": self.company,
				"docstatus": 1,
				"name": ("!=", self.name),
				"from_date": ("<=", self.to_date),
				"to_date": (">=", self.from_date),
			},
		)
		if other:
			frappe.throw(
				_("{0} already covers part of this period.").format(
					frappe.utils.get_link_to_form("VAT Adjustment", other)
				),
				title=_("Period Already Adjusted"),
			)

	@frappe.whitelist()
	def get_balances(self):
		self.set_balances()

	def set_balances(self):
		"""Use account balances up to To Date, so a late entry from an earlier period is not missed."""
		if not (self.company and self.to_date):
			return
		settings = self.get_tax_settings()

		def balance(account):
			return get_balance(self.company, account, self.to_date) if account else 0

		self.output_vat = -balance(settings.output_vat_account)
		self.input_vat = balance(settings.input_vat_account)
		self.vds_receivable = balance(settings.vds_receivable_account)
		self.vds_payable = -balance(settings.vds_payable_account) if settings.settle_vds_through_return else 0

		current = balance(settings.vat_current_account)
		self.credit_brought_forward = max(current, 0)
		unpaid = max(-current, 0)

		self.other_increase = sum(flt(d.amount) for d in self.adjustments if d.direction == INCREASE)
		self.other_decrease = sum(flt(d.amount) for d in self.adjustments if d.direction != INCREASE)
		self.total_due = flt(self.output_vat + self.vds_payable + self.other_increase, 2)
		self.total_credit = flt(
			self.input_vat + self.vds_receivable + self.other_decrease + self.credit_brought_forward, 2
		)
		net = flt(self.total_due - self.total_credit, 2)
		self.net_payable = max(0, net)
		self.credit_carried_forward = max(0, -net)
		self.due_date = add_days(self.to_date, settings.vat_return_due_days or 0)
		self.set_onload("warnings", self.get_warnings(settings, unpaid))

	def onload(self):
		if self.docstatus == 0 and self.company and self.to_date:
			settings = self.get_tax_settings()
			unpaid = max(-get_balance(self.company, settings.vat_current_account, self.to_date), 0)
			self.set_onload("warnings", self.get_warnings(settings, unpaid))

	def get_tax_settings(self):
		settings = get_settings(self.company)
		if not settings or not (
			settings.input_vat_account and settings.output_vat_account and settings.vat_current_account
		):
			frappe.throw(
				_("Set the Input VAT, Output VAT and VAT Current accounts in Bangladesh Tax Settings."),
				title=_("Tax Settings Missing"),
			)
		return settings

	def get_warnings(self, settings, unpaid):
		warnings = []
		if unpaid:
			warnings.append(
				_("VAT of {0} from earlier periods is still unpaid in the VAT Current Account.").format(
					frappe.format(unpaid, "Currency")
				)
			)

		invoice = frappe.qb.DocType("Purchase Invoice")
		tax = frappe.qb.DocType("Purchase Taxes and Charges")
		base = (
			frappe.qb.from_(invoice)
			.inner_join(tax)
			.on(tax.parent == invoice.name)
			.select(invoice.name)
			.distinct()
			.where(
				(invoice.docstatus == 1)
				& (invoice.company == self.company)
				& (invoice.posting_date[self.from_date : self.to_date])
				& (tax.account_head == settings.input_vat_account)
				& (tax.base_tax_amount_after_discount_amount > 0)
			)
		)

		missing = base.where((invoice.mushak_63_no.isnull()) | (invoice.mushak_63_no == "")).run(pluck=True)
		if missing:
			warnings.append(
				_("{0} purchase invoices claim input VAT without a Mushak 6.3 number: {1}").format(
					len(missing), list_names(missing)
				)
			)

		if settings.input_vat_claim_months:
			oldest = add_months(getdate(self.to_date), -settings.input_vat_claim_months)
			late = base.where(invoice.bill_date <= oldest).run(pluck=True)
			if late:
				warnings.append(
					_(
						"{0} supplier bills are older than {1} months, so their input VAT may no longer be claimable: {2}"
					).format(len(late), settings.input_vat_claim_months, list_names(late))
				)

		if flt(settings.bank_payment_threshold):
			cash = self.get_cash_paid_invoices(settings)
			if cash:
				warnings.append(
					_(
						"{0} bills above {1} were paid in cash, so their input VAT may not be claimable: {2}"
					).format(
						len(cash),
						frappe.format(settings.bank_payment_threshold, "Currency"),
						list_names(cash),
					)
				)
		return warnings

	def get_cash_paid_invoices(self, settings):
		invoice = frappe.qb.DocType("Purchase Invoice")
		tax = frappe.qb.DocType("Purchase Taxes and Charges")
		reference = frappe.qb.DocType("Payment Entry Reference")
		payment = frappe.qb.DocType("Payment Entry")
		account = frappe.qb.DocType("Account")
		return (
			frappe.qb.from_(invoice)
			.inner_join(tax)
			.on(tax.parent == invoice.name)
			.inner_join(reference)
			.on(
				(reference.reference_doctype == "Purchase Invoice")
				& (reference.reference_name == invoice.name)
			)
			.inner_join(payment)
			.on(payment.name == reference.parent)
			.inner_join(account)
			.on(account.name == payment.paid_from)
			.select(invoice.name)
			.distinct()
			.where(
				(invoice.docstatus == 1)
				& (payment.docstatus == 1)
				& (invoice.company == self.company)
				& (invoice.posting_date[self.from_date : self.to_date])
				& (tax.account_head == settings.input_vat_account)
				& (invoice.base_grand_total > settings.bank_payment_threshold)
				& (account.account_type == "Cash")
			)
			.run(pluck=True)
		)

	def on_submit(self):
		self.make_journal_entry()

	def on_cancel(self):
		if self.payment_entry and frappe.db.get_value("Journal Entry", self.payment_entry, "docstatus") == 1:
			frappe.throw(_("Cancel the treasury payment {0} first.").format(self.payment_entry))
		if self.journal_entry:
			journal = frappe.get_doc("Journal Entry", self.journal_entry)
			if journal.docstatus == 1:
				journal.flags.ignore_permissions = True
				journal.cancel()

	def make_journal_entry(self):
		settings = self.get_tax_settings()
		rows = [
			(settings.output_vat_account, self.output_vat),
			(settings.input_vat_account, -flt(self.input_vat)),
			(settings.vds_receivable_account, -flt(self.vds_receivable)),
			(settings.vds_payable_account, self.vds_payable),
		]
		for row in self.adjustments:
			rows.append((row.account, row.amount if row.direction == INCREASE else -flt(row.amount)))

		rows = [(account, flt(amount, 2)) for account, amount in rows if account and flt(amount, 2)]
		if not rows:
			frappe.throw(_("There is no VAT to adjust in this period."))
		rows.append((settings.vat_current_account, -flt(sum(amount for _account, amount in rows), 2)))

		journal = self.new_journal(rows, self.to_date, _("VAT adjustment {0}").format(self.name))
		journal.flags.ignore_permissions = True
		journal.submit()
		self.db_set("journal_entry", journal.name)

	def new_journal(self, rows, posting_date, remark):
		"""Rows are (account, amount): positive is a debit, negative a credit."""
		journal = frappe.new_doc("Journal Entry")
		journal.update({"company": self.company, "posting_date": posting_date, "user_remark": remark})
		cost_center = frappe.get_cached_value("Company", self.company, "cost_center")
		for account, amount in rows:
			if amount:
				journal.append(
					"accounts",
					{
						"account": account,
						"debit_in_account_currency": max(amount, 0),
						"credit_in_account_currency": max(-amount, 0),
						"cost_center": cost_center,
					},
				)
		return journal

	@frappe.whitelist()
	def create_treasury_payment(self, bank_account: str, posting_date: str, challan_no: str):
		"""Draft the payment of the net VAT, for the user to check and submit."""
		self.check_permission("write")
		if self.docstatus != 1 or not flt(self.net_payable):
			frappe.throw(_("There is no VAT to pay on this adjustment."))
		if self.payment_entry and frappe.db.get_value("Journal Entry", self.payment_entry, "docstatus") in (
			0,
			1,
		):
			frappe.throw(_("Payment {0} already exists.").format(self.payment_entry))

		settings = self.get_tax_settings()
		journal = self.new_journal(
			[(settings.vat_current_account, flt(self.net_payable)), (bank_account, -flt(self.net_payable))],
			posting_date,
			_("VAT paid to treasury for {0} to {1}").format(self.from_date, self.to_date),
		)
		journal.voucher_type = "Bank Entry"
		journal.cheque_no = challan_no
		journal.cheque_date = posting_date
		journal.insert()
		self.db_set("payment_entry", journal.name)
		return journal.name


@frappe.whitelist()
def get_next_period(company: str):
	"""The period after the last adjustment, using the return frequency in the settings."""
	frappe.has_permission("VAT Adjustment", throw=True)
	settings = get_settings(company)
	months = 3 if settings and settings.vat_return_frequency == "Quarterly" else 1

	last = frappe.db.get_value(
		"VAT Adjustment", {"company": company, "docstatus": 1}, "to_date", order_by="to_date desc"
	)
	if last:
		start = getdate(add_days(last, 1))
	else:
		start = getdate(add_months(getdate(), -months)).replace(day=1)
		if months == 3:
			start = start.replace(month=(start.month - 1) // 3 * 3 + 1)
	return {"from_date": start, "to_date": get_last_day(add_months(start, months - 1))}


def get_balance(company, account, to_date):
	gle = frappe.qb.DocType("GL Entry")
	result = (
		frappe.qb.from_(gle)
		.select(Sum(gle.debit) - Sum(gle.credit))
		.where(
			(gle.company == company)
			& (gle.account == account)
			& (gle.posting_date <= to_date)
			& (gle.is_cancelled == 0)
		)
		.run()
	)
	return flt(result[0][0], 2) if result else 0


def list_names(names):
	shown = ", ".join(names[:5])
	return shown + (_(" and {0} more").format(len(names) - 5) if len(names) > 5 else "")
