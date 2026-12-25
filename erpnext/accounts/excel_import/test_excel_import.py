# Copyright (c) 2026, ClickNBalance and contributors
# For license information, please see license.txt

from io import BytesIO

import frappe
from openpyxl import Workbook

from erpnext.accounts.doctype.error_guide.error_guide import find_guide, find_solution
from erpnext.accounts.doctype.journal_posting_tool.journal_posting_tool import (
	check_journals,
	create_quick_journal,
	get_drafts,
	post_journals,
)
from erpnext.accounts.excel_import.base import build_template, read_file
from erpnext.accounts.excel_import.handlers import HANDLERS, get_handler
from erpnext.regional.bangladesh.test_bangladesh import COMPANY, DATE, BangladeshTestCase


class TestExcelImport(BangladeshTestCase):
	def make_import(self, import_type, rows=None):
		if rows is None:
			content = build_template(get_handler(import_type, COMPANY))
		else:
			content = self.make_file(import_type, rows)
		file = frappe.get_doc(
			{
				"doctype": "File",
				"file_name": f"{frappe.generate_hash(length=6)}.xlsx",
				"content": content,
				"is_private": 1,
			}
		).insert()
		return frappe.get_doc(
			{
				"doctype": "Excel Import",
				"import_type": import_type,
				"company": COMPANY,
				"import_file": file.file_url,
			}
		).insert()

	def make_file(self, import_type, rows):
		columns = get_handler(import_type, COMPANY).columns
		workbook = Workbook()
		sheet = workbook.active
		sheet.append([c.label for c in columns])
		for row in rows:
			sheet.append([row.get(c.fieldname) for c in columns])
		output = BytesIO()
		workbook.save(output)
		return output.getvalue()

	def journal_rows(self, **second):
		common = {"voucher_no": "A", "posting_date": DATE}
		return [
			{**common, "account": "6210", "debit": 100},
			{**common, "account": "1111", "credit": 100, **second},
		]

	def test_every_sample_file_imports(self):
		frappe.get_doc({"doctype": "Location", "location_name": "Head Office"}).insert(
			ignore_if_duplicate=True
		)
		for import_type in HANDLERS:
			if import_type in ("Assets", "Account Codes"):
				continue  # need a fixed asset item, and an idle system
			with self.subTest(import_type):
				handler = get_handler(import_type, COMPANY)
				rows, unknown = read_file(build_template(handler), handler)
				self.assertTrue(rows)
				self.assertEqual(unknown, [])
				created, issues, count = handler.run(rows, False)
				self.assertEqual(issues, [])
				self.assertEqual(len(created), count)

	def test_vendor_file_updates_and_keeps_empty_cells(self):
		vendor = self.make_vendor("_Test BD Excel Supplier", bin_no="1234567890123", tax_id="123456789012")
		handler = get_handler("Suppliers", COMPANY)
		row = frappe._dict(_row=2, party_name="_Test BD Excel Supplier", psr_available="Yes")
		created, issues, _count = handler.run([row], False)
		self.assertEqual((created, issues), ([("Supplier", vendor.name)], []))
		vendor.reload()
		self.assertEqual((vendor.bin_no, vendor.psr_available), ("1234567890123", "Yes"))

	def test_problems_name_the_row_and_a_solution(self):
		handler = get_handler("Journal Entries", COMPANY)
		rows = [
			{"voucher_no": "A", "posting_date": DATE, "account": "6210", "debit": 100},
			{"voucher_no": "A", "posting_date": DATE, "account": "1111", "credit": 90},
			{"voucher_no": "B", "posting_date": "31/31/2026", "account": "9999", "debit": "ten"},
			{"voucher_no": "C", "posting_date": DATE, "account": "2110", "credit": 50},
			{"voucher_no": "C", "posting_date": DATE, "account": "6210", "debit": 50},
		]
		rows, _unknown = read_file(self.make_file("Journal Entries", rows), handler)
		created, issues, count = handler.run(rows, True)
		self.assertEqual((created, count), ([], 3))
		self.assertEqual(
			[(d["row_no"], d["column_name"]) for d in issues],
			[("2-3", ""), ("4", "Date"), ("4", "Account"), ("4", "Debit"), ("5", "Party")],
		)
		self.assertTrue(all(d["solution"] for d in issues), issues)

	def test_check_saves_nothing_and_post_saves_all(self):
		self.addCleanup(self.remove_committed)
		doc = self.make_import("Journal Entries", self.journal_rows())
		frappe.db.commit()  # nosemgrep
		before = frappe.db.count("Journal Entry")
		doc.check_file()
		doc.reload()
		self.assertEqual((doc.status, doc.record_count, doc.total_debit), ("Ready", 1, 100))
		self.assertEqual(frappe.db.count("Journal Entry"), before)

		doc.post()
		doc.reload()
		self.assertEqual(doc.status, "Posted")
		[[doctype, name]] = frappe.parse_json(doc.created_records)
		self.assertEqual(frappe.db.get_value(doctype, name, "docstatus"), 1)
		self.assertRaises(frappe.ValidationError, doc.post)

		bad = self.make_import(
			"Journal Entries",
			[*self.journal_rows(), {"voucher_no": "B", "posting_date": DATE, "account": "6210", "debit": 5}],
		)
		frappe.db.commit()  # nosemgrep
		bad.check_file()
		bad.reload()
		self.assertEqual((bad.status, bad.error_count), ("Has Errors", 1))
		self.assertRaises(frappe.ValidationError, bad.post)

	def remove_committed(self):
		frappe.db.rollback()
		for name in frappe.get_all("Journal Entry", {"company": COMPANY, "docstatus": 1}, pluck="name"):
			frappe.get_doc("Journal Entry", name).cancel()
		for doctype in ("GL Entry", "Payment Ledger Entry", "Journal Entry", "Excel Import"):
			frappe.db.delete(doctype, {"company": COMPANY})
		frappe.db.commit()  # nosemgrep

	def test_wrong_template_is_refused(self):
		handler = get_handler("Suppliers", COMPANY)
		content = build_template(get_handler("Journal Entries", COMPANY))
		self.assertRaisesRegex(frappe.ValidationError, "columns are missing", read_file, content, handler)


class TestJournalPosting(BangladeshTestCase):
	def quick(self, credit=100, submit=False):
		return create_quick_journal(
			COMPANY,
			DATE,
			[
				{"account": self.account("Office Rent"), "debit": 100},
				{"account": self.account("Petty Cash"), "credit": credit},
			],
			note="Rent",
			submit=submit,
		)

	def test_quick_journal(self):
		self.assertEqual(frappe.db.get_value("Journal Entry", self.quick(submit=True), "docstatus"), 1)

	def test_one_bad_journal_does_not_stop_the_others(self):
		good, bad = self.quick(), self.quick()
		frappe.db.set_value(
			"Journal Entry Account", {"parent": bad, "idx": 1}, "account", self.settings.output_vat_account
		)
		frappe.db.set_value(
			"Journal Entry Account", {"parent": bad, "idx": 1}, "debit_in_account_currency", 90
		)
		self.assertEqual({d.name for d in get_drafts(COMPANY, reference="Rent")}, {good, bad})
		results = {d["name"]: d for d in post_journals([bad, good])}
		self.assertTrue(results[good]["ok"])
		self.assertFalse(results[bad]["ok"])
		self.assertIn("Compare the two totals", results[bad]["solution"])
		self.assertEqual(frappe.db.get_value("Journal Entry", bad, "docstatus"), 0)


class TestErrorGuide(BangladeshTestCase):
	def test_known_messages(self):
		for message, title in {
			"Total Debit must be equal to Total Credit. The difference is 10": "Debit and credit differ",
			"Date <b>01-01-1990</b> is not in any active Fiscal Year": "Date is outside every fiscal year",
			"No Tax Withholding data found for the current posting date.": "TDS rate missing for the date",
			"Mandatory fields required in Journal Entry": "Required field is empty",
			"Supplier Abc does not exist.": "Value does not exist",
		}.items():
			self.assertEqual(getattr(find_guide(message), "name", None), title)
		self.assertEqual(find_solution("Something nobody has seen"), "")

	def test_bangla_solution(self):
		frappe.local.lang = "bn"
		self.addCleanup(setattr, frappe.local, "lang", "en")
		self.assertRegex(find_solution("Total Debit must be equal to Total Credit"), "[\u0980-\u09ff]")
