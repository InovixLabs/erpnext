# Copyright (c) 2026, ClickNBalance and contributors
# For license information, please see license.txt

import frappe
from frappe.utils import flt, getdate

from erpnext.regional.bangladesh.print_helpers import bd_mushak_63
from erpnext.regional.bangladesh.utils import get_settings, get_vds_rate
from erpnext.regional.report.purchase_vat_register.purchase_vat_register import execute as purchase_register
from erpnext.regional.report.sales_vat_register.sales_vat_register import execute as sales_register
from erpnext.regional.report.vat_return_summary.vat_return_summary import execute as return_summary
from erpnext.regional.report.vendor_tax_compliance.vendor_tax_compliance import execute as compliance
from erpnext.tests.utils import ERPNextTestSuite

COMPANY = "_Test Bangladesh Ltd"
DATE = "2026-12-10"


def make_company(chart="Bangladesh - Trading (with account codes)", name=COMPANY, abbr="_TBD"):
	if not frappe.db.exists("Fiscal Year", {"year_start_date": ("<=", DATE), "year_end_date": (">=", DATE)}):
		frappe.get_doc(
			{
				"doctype": "Fiscal Year",
				"year": "_Test BD 2026-27",
				"year_start_date": "2026-07-01",
				"year_end_date": "2027-06-30",
			}
		).insert()
	return frappe.get_doc(
		{
			"doctype": "Company",
			"company_name": name,
			"abbr": abbr,
			"country": "Bangladesh",
			"default_currency": "BDT",
			"create_chart_of_accounts_based_on": "Standard Template",
			"chart_of_accounts": chart,
		}
	).insert()


class BangladeshTestCase(ERPNextTestSuite):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		# the first company adds columns, which commits, so it is kept as a fixture for all tests
		if not frappe.db.exists("Bangladesh Tax Settings", COMPANY):
			make_company()
			frappe.db.commit()  # nosemgrep

	def setUp(self):
		super().setUp()
		frappe.defaults.set_user_default("Company", COMPANY)
		self.settings = get_settings(COMPANY)

	def account(self, name):
		return frappe.db.get_value("Account", {"company": COMPANY, "account_name": name})

	def template(self, doctype, title):
		return frappe.db.get_value(doctype, {"company": COMPANY, "title": title})

	def make_vendor(self, name="_Test BD Vendor", **values):
		return frappe.get_doc(
			{"doctype": "Supplier", "supplier_name": name, "supplier_group": "_Test Supplier Group", **values}
		).insert()

	def make_customer(self, name="_Test BD Customer"):
		return frappe.get_doc(
			{"doctype": "Customer", "customer_name": name, "customer_type": "Company"}
		).insert()

	def make_item(self, code="_Test BD Service"):
		if not frappe.db.exists("Item", code):
			frappe.get_doc(
				{
					"doctype": "Item",
					"item_code": code,
					"item_group": "All Item Groups",
					"stock_uom": "Nos",
					"is_stock_item": 0,
				}
			).insert()
		return code

	def make_purchase(
		self, vendor, rate=10000, template="Purchase VAT 15% - claimable", submit=True, **values
	):
		from erpnext.controllers.accounts_controller import get_taxes_and_charges

		doctype = "Purchase Taxes and Charges Template"
		template = self.template(doctype, template)
		service = values.pop("vds_service", None)
		doc = frappe.get_doc(
			{
				"doctype": "Purchase Invoice",
				"company": COMPANY,
				"supplier": vendor.name,
				"posting_date": DATE,
				"set_posting_time": 1,
				"bill_no": frappe.generate_hash(length=6),
				"bill_date": DATE,
				"currency": "BDT",
				"conversion_rate": 1,
				"taxes_and_charges": template,
				"items": [
					{
						"item_code": self.make_item(),
						"qty": 1,
						"rate": rate,
						"expense_account": self.account("Miscellaneous Expenses"),
						"vds_service": service,
					}
				],
				"taxes": get_taxes_and_charges(doctype, template),
				**values,
			}
		).insert()
		if submit:
			doc.submit()
		return doc

	def make_sale(self, customer, rate=20000):
		from erpnext.controllers.accounts_controller import get_taxes_and_charges

		doctype = "Sales Taxes and Charges Template"
		template = self.template(doctype, "Sales VAT 15%")
		return (
			frappe.get_doc(
				{
					"doctype": "Sales Invoice",
					"company": COMPANY,
					"customer": customer.name,
					"posting_date": DATE,
					"set_posting_time": 1,
					"due_date": DATE,
					"currency": "BDT",
					"conversion_rate": 1,
					"items": [{"item_code": self.make_item(), "qty": 2, "rate": rate / 2}],
					"taxes_and_charges": template,
					"taxes": get_taxes_and_charges(doctype, template),
				}
			)
			.insert()
			.submit()
		)


class TestBangladeshSetup(BangladeshTestCase):
	def test_every_chart_creates_a_working_company(self):
		for index, chart in enumerate(("Manufacturing", "Service")):
			name = f"_Test Bangladesh {chart}"
			make_company(f"Bangladesh - {chart} (with account codes)", name, f"_TB{index}")
			settings = get_settings(name)
			self.assertEqual(settings.business_tax_profile, chart)
			company = frappe.get_doc("Company", name)
			for field in (
				"default_receivable_account",
				"default_payable_account",
				"default_cash_account",
				"default_income_account",
				"default_expense_account",
				"round_off_account",
			):
				self.assertTrue(company.get(field), f"{chart}: {field}")
			defaults = [
				company.default_cash_account,
				company.default_bank_account,
				company.default_payable_account,
			]
			names = [frappe.db.get_value("Account", d, "account_name") for d in defaults]
			self.assertEqual(names, ["Cash", "Main Bank Account", "Creditors"])
			missing = frappe.get_all(
				"Account", {"company": name, "account_number": ("in", ["", None])}, pluck="name"
			)
			self.assertFalse(missing)

	def test_running_the_setup_again_keeps_user_changes(self):
		from erpnext.regional.bangladesh.setup import setup_company_taxes

		category = frappe.get_doc("Tax Withholding Category", "TDS - Supply of Goods")
		category.rates[0].tax_withholding_rate = 4.25
		category.save()
		service = frappe.get_doc("VDS Service", "Security Service")
		service.rates[0].rate = 11
		service.save()

		self.assertEqual(setup_company_taxes(COMPANY), [])
		category.reload()
		self.assertEqual(category.rates[0].tax_withholding_rate, 4.25)
		self.assertEqual(get_vds_rate("Security Service", DATE), 11)

	def test_old_company_with_standard_chart(self):
		from erpnext.regional.doctype.bangladesh_tax_settings.bangladesh_tax_settings import setup_for_company

		name = "_Test Bangladesh Old"
		make_company("Standard", name, "_TBO")
		frappe.delete_doc("Bangladesh Tax Settings", name)
		setup_for_company(name)
		self.assertTrue(get_settings(name).output_vat_account)

	def test_vds_rates_cannot_overlap(self):
		service = frappe.get_doc("VDS Service", "Security Service")
		service.append("rates", {"from_date": "2027-07-01", "rate": 12})
		self.assertRaises(frappe.ValidationError, service.save)

		service.reload()
		service.append("rates", {"from_date": "2027-07-01", "rate": 12})
		service.rates[0].to_date = "2027-06-30"
		service.save()
		self.assertEqual(get_vds_rate("Security Service", "2027-07-01"), 12)


class TestVendor(BangladeshTestCase):
	def test_number_lengths_follow_the_settings(self):
		with self.assertRaisesRegex(frappe.ValidationError, "BIN must have"):
			self.make_vendor("_Test BD Short BIN", bin_no="123")
		self.settings = frappe.get_doc("Bangladesh Tax Settings", COMPANY)
		self.settings.bin_length = 3
		self.settings.save()
		self.assertEqual(self.make_vendor("_Test BD Short BIN", bin_no=" 1-23 ").bin_no, "123")

	def test_registered_vendor_needs_a_bin(self):
		with self.assertRaisesRegex(frappe.ValidationError, "BIN is required"):
			self.make_vendor(vat_status="VAT Registered")

	def test_psr_decides_the_group(self):
		vendor = self.make_vendor(psr_available="Yes", psr_valid_till="2099-01-01")
		self.assertEqual(vendor.tax_withholding_group, "PSR Available")
		vendor.psr_valid_till = "2020-01-01"
		vendor.save()
		self.assertEqual(vendor.tax_withholding_group, "PSR Missing")

	def test_compliance_report_lists_what_is_missing(self):
		vendor = self.make_vendor()
		row = next(d for d in compliance({})[1] if d.name == vendor.name)
		self.assertIn("TIN missing", row.problems)
		self.assertIn("PSR missing", row.problems)


class TestDeductions(BangladeshTestCase):
	def test_vds_reduces_what_the_vendor_is_paid(self):
		invoice = self.make_purchase(self.make_vendor(), vds_service="Security Service")
		rate = get_vds_rate("Security Service", DATE)
		self.assertEqual(invoice.total_vds, 10000 * rate / 100)
		self.assertEqual(invoice.grand_total, 11500 - invoice.total_vds)
		self.assertEqual(self.balance(self.settings.vds_payable_account), -invoice.total_vds)

	def test_vds_row_is_not_repeated_on_save(self):
		invoice = self.make_purchase(self.make_vendor(), vds_service="Security Service", submit=False)
		total = invoice.grand_total
		invoice.save()
		self.assertEqual(len(invoice.taxes), 2)
		self.assertEqual(invoice.grand_total, total)
		invoice.apply_vds = 0
		invoice.save()
		self.assertEqual((len(invoice.taxes), invoice.grand_total), (1, 11500))

	def test_vds_follows_the_dated_rate_and_an_edited_one(self):
		service = frappe.get_doc("VDS Service", "Security Service")
		service.rates[0].to_date = "2026-12-01"
		service.append("rates", {"from_date": "2026-12-02", "rate": 7})
		service.save()
		invoice = self.make_purchase(self.make_vendor(), vds_service="Security Service", submit=False)
		self.assertEqual(invoice.total_vds, 700)
		invoice.edit_vds_rates = 1
		invoice.items[0].vds_rate = 2
		invoice.save()
		self.assertEqual(invoice.total_vds, 200)

	def test_no_rate_for_the_date_is_explained(self):
		service = frappe.get_doc("VDS Service", "Security Service")
		service.rates[0].to_date = "2026-12-01"
		service.save()
		with self.assertRaisesRegex(frappe.ValidationError, "has no rate for"):
			self.make_purchase(self.make_vendor(), vds_service="Security Service")

	def test_tds_is_higher_without_psr(self):
		for psr, expected in (("Yes", 500), ("No", 750)):
			vendor = self.make_vendor(
				f"_Test BD TDS {psr}", psr_available=psr, tax_withholding_category="TDS - Supply of Goods"
			)
			invoice = self.make_purchase(vendor, apply_tds=1)
			tds = [d for d in invoice.taxes if d.account_head == self.settings.tds_payable_account]
			self.assertEqual(sum(d.tax_amount for d in tds), expected, psr)

	def test_vds_and_tds_on_one_invoice(self):
		vendor = self.make_vendor(psr_available="Yes", tax_withholding_category="TDS - Supply of Goods")
		invoice = self.make_purchase(vendor, apply_tds=1, vds_service="Security Service")
		self.assertEqual(invoice.outstanding_amount, 11500 - invoice.total_vds - 500)

	def test_surcharge_change_updates_the_rates(self):
		from erpnext.regional.doctype.bangladesh_tax_settings.bangladesh_tax_settings import (
			recalculate_psr_missing_rates,
		)

		settings = frappe.get_doc("Bangladesh Tax Settings", COMPANY)
		settings.psr_missing_surcharge = 100
		settings.save()
		recalculate_psr_missing_rates(COMPANY, "2026-07-01")
		rates = frappe.get_doc("Tax Withholding Category", "TDS - Supply of Goods").rates
		row = next(d for d in rates if d.tax_withholding_group == "PSR Missing")
		self.assertEqual(row.tax_withholding_rate, 10)

	def balance(self, account):
		return flt(
			frappe.db.get_value(
				"GL Entry",
				{"account": account, "is_cancelled": 0},
				[{"SUM": "debit"}, {"SUM": "credit"}],
				as_dict=False,
			)[0]
		) - flt(
			frappe.get_all(
				"GL Entry", {"account": account, "is_cancelled": 0}, [{"SUM": "credit", "as": "c"}]
			)[0].c
		)


class TestVATReturn(BangladeshTestCase):
	def certificate(self, kind, party, **values):
		field = "supplier" if kind == "Issued to Vendor" else "customer"
		doc = frappe.new_doc("VAT Deduction Certificate")
		doc.update(
			{"certificate_type": kind, "company": COMPANY, "posting_date": DATE, field: party.name, **values}
		)
		doc.fetch_invoices()
		return doc

	def adjustment(self, **values):
		doc = frappe.new_doc("VAT Adjustment")
		doc.update({"company": COMPANY, "from_date": "2026-12-01", "to_date": "2026-12-31", **values})
		return doc

	def test_issued_certificate(self):
		vendor = self.make_vendor()
		invoice = self.make_purchase(vendor, vds_service="Security Service")
		certificate = self.certificate("Issued to Vendor", vendor)
		certificate.insert().submit()
		self.assertEqual(certificate.total_vds, invoice.total_vds)
		self.assertEqual(certificate.items[0].vat_amount, 1500)

		invoice.reload()
		self.assertEqual(invoice.vds_certificate, certificate.name)
		self.assertRaises(frappe.ValidationError, invoice.cancel)
		self.assertIn(
			"মূসক-৬.৬", frappe.get_print("VAT Deduction Certificate", certificate.name, "Mushak 6.6")
		)

		certificate.reload()
		certificate.cancel()
		invoice.reload()
		self.assertFalse(invoice.vds_certificate)
		invoice.cancel()

	def test_received_certificate_settles_the_invoice(self):
		customer = self.make_customer()
		invoice = self.make_sale(customer)
		certificate = self.certificate("Received from Customer", customer, certificate_no="66-1")
		certificate.insert().submit()
		invoice.reload()
		self.assertEqual(invoice.outstanding_amount, 20000)
		certificate.reload()
		certificate.cancel()
		invoice.reload()
		self.assertEqual(invoice.outstanding_amount, 23000)

	def test_reports_and_adjustment_agree(self):
		vendor = self.make_vendor()
		purchase = self.make_purchase(vendor, vds_service="Security Service")
		self.make_purchase(vendor, 1000, "Purchase VAT 15% - not claimable")
		sale = self.make_sale(self.make_customer())

		period = {"company": COMPANY, "from_date": "2026-12-01", "to_date": "2026-12-31"}
		rows = purchase_register(period)[1]
		self.assertEqual([d.claimable_vat for d in rows], [1500, 0])
		self.assertEqual([d.non_claimable_vat for d in rows], [0, 150])
		self.assertEqual(rows[0].vds, purchase.total_vds)
		self.assertEqual(sales_register(period)[1][0].output_vat, 3000)

		expected = 3000 + purchase.total_vds - 1500
		summary = return_summary(period)[4][0]
		self.assertEqual(summary["value"], expected)

		adjustment = self.adjustment()
		adjustment.insert().submit()
		self.assertEqual(adjustment.net_payable, expected)
		self.assertEqual(getdate(adjustment.due_date), getdate("2027-01-15"))
		self.assertTrue(any("Mushak 6.3" in w for w in adjustment.get_onload("warnings")))

		# the VAT accounts are cleared, so a second adjustment of the month is refused
		again = self.adjustment()
		self.assertRaises(frappe.ValidationError, again.insert)

		payment = adjustment.create_treasury_payment(self.account("Petty Cash"), "2027-01-10", "CH-1")
		self.assertEqual(frappe.db.get_value("Journal Entry", payment, "total_debit"), expected)

		lines = bd_mushak_63(sale)
		self.assertEqual((lines.value, lines.vat, lines.lines[0].vat_rate), (20000, 3000, 15))
		self.assertIn("মূসক-৬.৩", frappe.get_print("Sales Invoice", sale.name, "Mushak 6.3"))

	def test_credit_is_carried_forward(self):
		self.make_purchase(self.make_vendor())
		adjustment = self.adjustment()
		adjustment.insert().submit()
		self.assertEqual((adjustment.net_payable, adjustment.credit_carried_forward), (0, 1500))

		following = self.adjustment(from_date="2027-01-01", to_date="2027-01-31")
		following.set_balances()
		self.assertEqual(following.credit_brought_forward, 1500)
