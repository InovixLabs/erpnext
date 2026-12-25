import json
from pathlib import Path

import frappe

from erpnext.tests.utils import ERPNextTestSuite
from erpnext.utilities.search_words import SEARCH_WORDS, get_route, search

SECTIONS = [
	"Home",
	"Sales",
	"Purchases",
	"Stock",
	"Accounts",
	"Manufacturing",
	"Employees",
	"Payroll",
	"Projects",
	"Assets",
	"Support",
	"Settings",
]


def read_sidebars():
	files = Path(frappe.get_app_path("erpnext")).glob("*/sidebar/*/*.json")
	return {doc["title"]: doc for doc in (json.loads(file.read_text()) for file in files)}


class TestMenu(ERPNextTestSuite):
	def test_dock_has_every_section_in_order(self):
		dock = json.loads(Path(frappe.get_app_path("erpnext", "dock", "erpnext", "erpnext.json")).read_text())
		self.assertEqual([row["link_to"] for row in dock["items"] if not row["hidden"]], SECTIONS)
		self.assertEqual(set(read_sidebars()), set(SECTIONS))

	def test_every_entry_opens_something_that_exists(self):
		for title, sidebar in read_sidebars().items():
			for item in sidebar["items"]:
				if item["type"] != "Link" or item["link_type"] == "URL":
					continue
				with self.subTest(section=title, entry=item["label"]):
					self.assertTrue(frappe.db.exists(item["link_type"], item["link_to"]))

	def test_no_entry_is_listed_twice(self):
		for title, sidebar in read_sidebars().items():
			links = [
				(item["link_type"], item.get("link_to"), item.get("url"), item.get("filters"))
				for item in sidebar["items"]
				if item["type"] == "Link"
			]
			with self.subTest(section=title):
				self.assertEqual(len(links), len(set(links)))

	def test_sections_follow_one_order(self):
		"""Daily work, then folders that start closed, ending with Reports and Setup."""
		for title, sidebar in read_sidebars().items():
			items = sidebar["items"]
			folders = [item for item in items if item["type"] == "Section Break"]
			with self.subTest(section=title):
				self.assertEqual(items[0]["label"], "Overview")
				self.assertTrue(all(folder["keep_closed"] for folder in folders))
				first = items.index(folders[0])
				self.assertFalse(any(item["child"] for item in items[:first]))
				if title not in ("Home", "Settings"):
					self.assertEqual([folder["label"] for folder in folders[-2:]], ["Reports", "Setup"])

	def test_merged_modules_name_a_section(self):
		modules = {sidebar["module"] for sidebar in read_sidebars().values()}
		for module, heirs in frappe.get_hooks("code_only_modules", app_name="erpnext").items():
			with self.subTest(module=module):
				self.assertNotIn(module, modules)
				self.assertTrue(set(heirs) <= modules)


class TestSearchWords(ERPNextTestSuite):
	def test_words_open_screens_that_exist(self):
		for kind, name, *_rest in SEARCH_WORDS:
			with self.subTest(name=name):
				self.assertTrue(frappe.db.exists(kind, name))

	def test_everyday_words(self):
		for word, screen in {
			"payslip": "Salary Slip",
			"Salary  Sheet": "Salary Register",
			"credit note": "Credit Note",
			"challan": "Delivery Note",
			"cash book": "General Ledger",
			"bill": "Purchase Invoice",
			"vendor": "Supplier",
			"voucher": "Journal Entry",
			"staff": "Employee",
		}.items():
			with self.subTest(word=word):
				best = max(search(word), key=lambda result: result["index"])
				self.assertEqual(best["label"], screen)

	def test_credit_note_lists_only_returns(self):
		result = search("credit note")[0]
		self.assertEqual(result["route"], ["List", "Sales Invoice"])
		self.assertEqual(result["route_options"], {"is_return": 1})

	def test_two_letters_must_be_a_whole_word(self):
		self.assertEqual([result["route"][1] for result in search("po")], ["Purchase Order"])
		self.assertFalse(search("ch"))

	def test_settings_open_as_a_form(self):
		self.assertEqual(get_route("DocType", "Journal Posting Tool")[0], "Form")

	def test_only_what_the_user_may_open(self):
		with self.set_user("Guest"):
			self.assertFalse(search("payslip"))
			self.assertFalse(search("cash book"))


class TestMenuOfRoleProfile(ERPNextTestSuite):
	def make_user(self, **values):
		return frappe.get_doc(
			{
				"doctype": "User",
				"email": f"_test_menu_{frappe.generate_hash(length=6)}@example.com",
				"first_name": "Menu",
				"send_welcome_email": 0,
				"role_profiles": [{"role_profile": "Sales"}],
				**values,
			}
		).insert()

	def test_role_profile_brings_its_menu(self):
		user = self.make_user()
		self.assertEqual(user.module_profile, "Sales")
		blocked = {row.module for row in user.block_modules}
		self.assertIn("Payroll", blocked)
		self.assertNotIn("Selling", blocked)
		self.assertNotIn("Home", blocked)

	def test_a_cleared_menu_stays_cleared(self):
		user = self.make_user()
		user.module_profile = None
		user.block_modules = []
		user.save()
		self.assertFalse(user.module_profile)

	def test_a_chosen_menu_is_kept(self):
		self.assertEqual(self.make_user(module_profile="HR").module_profile, "HR")
