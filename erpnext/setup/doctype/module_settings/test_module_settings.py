# Copyright (c) 2026, Inovix Labs and Contributors
# See license.txt

import frappe
from frappe.boot import get_module_sidebars
from frappe.utils.modules import get_blocked_modules

from erpnext.setup import module_switches
from erpnext.setup.module_switches import PARTS, SECTIONS, get_desktop_page, get_hidden_screens, is_hidden
from erpnext.tests.utils import ERPNextTestSuite
from erpnext.utilities.search_words import search


class TestModuleSettings(ERPNextTestSuite):
	def setUp(self):
		self.switch()

	def tearDown(self):
		super().tearDown()
		frappe.clear_cache()

	def switch(self, *off):
		settings = frappe.get_doc("Module Settings")
		settings.update({name: int(name not in off) for name in (*SECTIONS, *PARTS)})
		settings.save()
		# a request reads the settings once
		frappe.local.request_cache.clear()

	def get_menu(self):
		"""The entries of each sidebar, as the browser shows them."""
		rows = get_hidden_screens()["rows"]
		return {
			name: [item["label"] for item in sidebar["items"] if item["key"] not in rows.get(name, ())]
			for name, sidebar in get_module_sidebars().items()
		}

	def test_every_switch_has_a_field_and_a_place_in_the_menu(self):
		fields = {field.fieldname for field in frappe.get_meta("Module Settings").fields if field.default}
		self.assertEqual(fields, {*SECTIONS, *PARTS})
		sidebars = {row.module: row.name for row in frappe.get_all("Sidebar", fields=["name", "module"])}
		folders = {(entry.sidebar, entry.folder) for entry in module_switches.get_menu_entries()}
		for name, part in PARTS.items():
			with self.subTest(part=name):
				self.assertIn((sidebars[SECTIONS[part.section]], part.folder), folders)

	def test_everything_is_on_at_first(self):
		frappe.db.delete("Singles", {"doctype": "Module Settings"})
		frappe.clear_cache()
		self.assertEqual(module_switches.get_switched_off(), set())
		bootinfo = frappe._dict()
		module_switches.add_to_boot(bootinfo)
		self.assertNotIn("switched_off", bootinfo)

	def test_a_section_disappears_for_everyone_and_comes_back(self):
		self.assertIn("Support", self.get_menu())
		self.switch("support")
		for user in ("Administrator", "test@example.com"):
			with self.subTest(user=user), self.set_user(user):
				self.assertIn("Support", get_blocked_modules())
				self.assertNotIn("Support", get_module_sidebars())
		self.assertNotIn("Support Settings", self.get_menu()["Settings"])
		self.assertTrue(is_hidden("DocType", "Issue"))
		self.assertFalse(search("ticket"))

		self.switch()
		self.assertIn("Support", self.get_menu())
		self.assertIn("Support Settings", self.get_menu()["Settings"])
		self.assertTrue(search("ticket"))

	def test_each_section_takes_only_itself_away(self):
		everything = self.get_menu()
		for section, module in SECTIONS.items():
			self.switch(section)
			sidebar = frappe.db.get_value("Sidebar", {"module": module, "app": "erpnext"})
			with self.subTest(section=section):
				self.assertEqual(set(everything) - set(self.get_menu()), {sidebar})

	def test_each_part_takes_its_folder_away_and_leaves_the_section(self):
		everything = self.get_menu()
		for name, part in PARTS.items():
			self.switch(name)
			sidebar = frappe.db.get_value("Sidebar", {"module": SECTIONS[part.section], "app": "erpnext"})
			menu = self.get_menu()
			with self.subTest(part=name):
				self.assertEqual(set(everything), set(menu))
				self.assertIn(part.folder, everything[sidebar])
				self.assertNotIn(part.folder, menu[sidebar])
				self.assertIn("Setup", menu[sidebar])

	def test_crm_takes_its_reports_and_settings_with_it(self):
		self.switch("crm")
		menu = self.get_menu()
		for label in ("Lead", "Opportunity", "Lead Details", "Sales Funnel", "CRM Settings", "Leads"):
			self.assertNotIn(label, menu["Sales"])
		for label in ("Customer", "Quotation", "Sales Analytics", "Selling Settings"):
			self.assertIn(label, menu["Sales"])
		self.assertNotIn("Leads Dashboard", menu["Home"])
		self.assertNotIn("CRM Settings", menu["Settings"])
		self.assertTrue(is_hidden("DocType", "Lead"))
		self.assertTrue(is_hidden("Report", "Lead Details"))
		# email groups belong to the framework, not to CRM
		self.assertFalse(is_hidden("DocType", "Email Group"))

	def test_a_part_is_off_with_its_section(self):
		self.switch("sales")
		self.assertTrue(is_hidden("DocType", "Lead"))
		self.assertTrue(is_hidden("DocType", "POS Invoice"))

	def test_shared_screens_stay_while_another_module_shows_them(self):
		self.switch("stock")
		self.assertFalse(is_hidden("DocType", "Item"))
		self.assertFalse(is_hidden("DocType", "Delivery Note"))
		# also in Manufacturing
		self.assertFalse(is_hidden("DocType", "Stock Entry"))
		self.assertTrue(is_hidden("DocType", "Stock Reconciliation"))
		self.assertTrue(is_hidden("Report", "Stock Balance"))

	def test_settings_and_home_always_stay(self):
		self.switch(*SECTIONS, *PARTS)
		menu = self.get_menu()
		self.assertIn("Module Settings", menu["Settings"])
		self.assertIn("Home", menu)
		self.assertNotIn("Dashboards", menu["Home"])
		self.assertFalse(is_hidden("DocType", "Company"))
		self.assertFalse(is_hidden("DocType", "Module Settings"))

	def test_home_page_leaves_out_what_is_off(self):
		self.switch("purchases", "accounts")
		content = get_desktop_page({"name": "Home", "title": "Home", "public": 1})
		shortcuts = {row["link_to"] for row in content["shortcuts"]["items"]}
		self.assertIn("Customer", shortcuts)
		self.assertNotIn("Supplier", shortcuts)
		self.assertNotIn("Purchase Invoice", shortcuts)

	def test_home_guide_leaves_out_what_is_off(self):
		def get_steps():
			content = get_desktop_page({"name": "Home", "title": "Home", "public": 1})
			return {
				step.get("module") for guide in content["onboardings"]["items"] for step in guide["items"]
			}

		with self.change_settings("System Settings", {"enable_onboarding": 1}):
			self.assertIn("Quality Management", get_steps())
			self.switch("quality")
			self.assertNotIn("Quality Management", get_steps())

	def test_permissions_do_not_change(self):
		self.switch("support")
		self.assertTrue(frappe.has_permission("Issue", "read"))
		self.assertTrue(frappe.get_list("Issue", limit=1) is not None)

	def test_every_screen_named_in_a_part_is_in_its_section(self):
		"""A renamed report would otherwise stay in the menu unnoticed."""
		listed = {
			entry.screen[1]: entry.switch for entry in module_switches.get_menu_entries() if entry.screen
		}
		for name, part in PARTS.items():
			for screen in part.screens:
				with self.subTest(part=name, screen=screen):
					self.assertIn(screen, listed)

	def test_only_a_system_manager_can_change_it(self):
		user = frappe.get_doc(
			{
				"doctype": "User",
				"email": "module-switch@example.com",
				"first_name": "Module Switch",
				"send_welcome_email": 0,
				"roles": [{"role": "Sales User"}],
			}
		).insert()
		self.assertFalse(frappe.has_permission("Module Settings", "write", user=user.name))
		self.assertFalse(frappe.has_permission("Module Settings", "read", user=user.name))
