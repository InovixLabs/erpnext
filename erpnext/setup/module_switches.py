"""Which modules the administrator has switched on, and what the menu and search leave out for the rest.

The switches are the check boxes of Module Settings. Switching a module off hides it for everyone. It
deletes nothing and changes no permission, so a screen of a hidden module still opens by its address for
people who may read it, and what the module does in the background goes on.

A switch covers either a whole section of the menu or one part of a section, such as Leads in Sales:

- A section is hidden by blocking its module for every user, which is how the desk hides a module for one
  user. See `ModuleSwitchUser`.
- The entries of a part are taken out of the menu in the browser (`module_switches.js`), from the list
  that `add_to_boot` sends.

A screen that is also listed under a module that is still on stays, there and in search.
"""

import frappe
from frappe.utils import cint

# field in Module Settings: the module of the section's sidebar
SECTIONS = {
	"sales": "Selling",
	"purchases": "Buying",
	"stock": "Stock",
	"accounts": "Accounts",
	"manufacturing": "Manufacturing",
	"employees": "HR Setup",
	"payroll": "Payroll",
	"projects": "Projects",
	"assets": "Assets",
	"support": "Support",
}

# field in Module Settings: the section it is part of, its folder there, its own modules, and the screens
# that belong to it although they are listed in another folder and have another module
PARTS = {
	"crm": frappe._dict(section="sales", folder="Leads", modules=("CRM",), screens=("sales-funnel",)),
	"point_of_sale": frappe._dict(
		section="sales", folder="Point of Sale", modules=(), screens=("POS Settings", "POS Register")
	),
	"subcontracting": frappe._dict(
		section="manufacturing", folder="Subcontracting", modules=("Subcontracting",), screens=()
	),
	"quality": frappe._dict(
		section="manufacturing",
		folder="Quality",
		modules=("Quality Management",),
		screens=("Quality Inspection Summary",),
	),
	"expenses": frappe._dict(
		section="employees",
		folder="Expenses & Travel",
		modules=("Expenses",),
		screens=("Expense Claim", "Employee Advance Summary", "Unpaid Expense Claim", "Vehicle Expenses"),
	),
	"hiring": frappe._dict(
		section="employees", folder="Hiring", modules=("Recruitment",), screens=("Recruitment Analytics",)
	),
	"performance": frappe._dict(
		section="employees", folder="Performance", modules=("Performance",), screens=("Appraisal Overview",)
	),
	"training": frappe._dict(section="employees", folder="Training", modules=(), screens=()),
}

# folders that repeat screens of the sections: each entry goes with the section it comes from
REPEATED = {("Home", "Dashboards"), ("Setup", "Section Settings")}

KINDS = ("DocType", "Report", "Page", "Dashboard", "Workspace")


def get_switched_off() -> set[str]:
	"""The switches that are off. A part is off when its section is."""
	off = frappe.cache.get_value("switched_off_modules")
	if off is None:
		saved = frappe.db.get_singles_dict("Module Settings")
		# a switch nobody has saved yet is on
		off = [switch for switch in (*SECTIONS, *PARTS) if not cint(saved.get(switch, 1))]
		off += [name for name, part in PARTS.items() if part.section in off and name not in off]
		frappe.cache.set_value("switched_off_modules", off)
	return set(off)


def get_switches_of_modules() -> dict[str, set[str]]:
	"""The switches that show each module. A module merged into two sections is shown by either."""
	switches = {module: {section} for section, module in SECTIONS.items()}
	for module, heirs in (frappe.get_hooks("code_only_modules", app_name="erpnext") or {}).items():
		if owners := {section for section, name in SECTIONS.items() if name in heirs}:
			switches[module] = owners
	for name, part in PARTS.items():
		switches.update({module: {name} for module in part.modules})
	return switches


def get_hidden_modules() -> set[str]:
	off = get_switched_off()
	if not off:
		return set()
	return {module for module, switches in get_switches_of_modules().items() if switches <= off}


def is_hidden(kind: str, name: str) -> bool:
	return bool(get_switched_off()) and name in get_hidden_screens()["screens"].get(kind, ())


@frappe.request_cache
def get_hidden_screens() -> dict:
	"""What the switches hide: `rows` are the menu entries to take out, by sidebar, and `screens` the names
	to leave out of search, by kind."""
	off = get_switched_off()
	if not off:
		return {"rows": {}, "screens": {}}

	entries = get_menu_entries()
	placed = {}
	for entry in entries:
		if entry.switch and entry.screen:
			placed.setdefault(entry.screen, set()).add(entry.switch)

	switches_of_modules = get_switches_of_modules()
	modules = get_modules_of_screens()
	rows, kept_folders, folders = {}, set(), {}
	always_listed = set()
	for entry in entries:
		if entry.is_folder:
			folders[(entry.sidebar, entry.folder)] = entry.key
			continue
		switches = {entry.switch} if entry.switch else set()
		if entry.repeated:
			switches = placed.get(entry.screen) or switches_of_modules.get(modules.get(entry.screen), set())
		if switches and switches <= off:
			rows.setdefault(entry.sidebar, []).append(entry.key)
			continue
		kept_folders.add((entry.sidebar, entry.folder))
		if not switches:
			always_listed.add(entry.screen)

	for (sidebar, folder), key in folders.items():
		if sidebar in rows and (sidebar, folder) not in kept_folders:
			rows[sidebar].append(key)

	screens = {}
	for screen, module in modules.items():
		switches = placed.get(screen) or switches_of_modules.get(module)
		if switches and switches <= off and screen not in always_listed:
			screens.setdefault(screen[0], []).append(screen[1])

	return {"rows": rows, "screens": screens}


def get_menu_entries() -> list[frappe._dict]:
	"""Every entry of the app's sidebars with the switch that shows it, or none when it always shows."""
	from frappe.desk.doctype.sidebar.sidebar import get_sidebar_items, item_key

	sidebars = frappe.get_all(
		"Sidebar", filters={"app": "erpnext", "standard": 1}, fields=["name", "module"], order_by="name"
	)
	items = get_sidebar_items([sidebar.name for sidebar in sidebars])
	sections = {module: section for section, module in SECTIONS.items()}
	modules = get_modules_of_screens()

	entries = []
	for sidebar in sidebars:
		section = sections.get(sidebar.module)
		folder = None
		for item in items.get(sidebar.name, []):
			if item.type == "Section Break":
				folder = item.label
			elif not item.child:
				folder = None

			screen = (item.link_type, item.link_to) if item.link_to else None
			entries.append(
				frappe._dict(
					sidebar=sidebar.name,
					folder=folder,
					key=item_key(item),
					is_folder=item.type == "Section Break",
					screen=screen,
					repeated=(sidebar.module, folder) in REPEATED,
					switch=get_part(section, folder, screen, modules.get(screen)) or section,
				)
			)
	return entries


def get_part(section: str | None, folder: str | None, screen: tuple | None, module: str | None) -> str | None:
	for name, part in PARTS.items():
		if part.section == section and (
			folder == part.folder or module in part.modules or (screen and screen[1] in part.screens)
		):
			return name
	return None


def get_modules_of_screens() -> dict[tuple[str, str], str]:
	"""The module of every screen the app ships. Screens of the framework belong to no switch, so they stay
	in search."""
	app_modules = frappe.get_all("Module Def", filters={"app_name": "erpnext"}, pluck="name")
	modules = {}
	for kind in KINDS:
		filters = {"module": ("in", app_modules)}
		if kind == "DocType":
			filters["istable"] = 0
		for row in frappe.get_all(kind, filters=filters, fields=["name", "module"]):
			modules[(kind, row.name)] = row.module
	return modules


class ModuleSwitchUser:
	"""Hides the switched off modules from every user (`extend_doctype_class` for User)."""

	def get_blocked_modules(self):
		blocked = super().get_blocked_modules()
		return [*blocked, *sorted(get_hidden_modules() - set(blocked))]


def add_to_boot(bootinfo):
	if get_switched_off():
		bootinfo.switched_off = get_hidden_screens()


@frappe.whitelist()
@frappe.read_only()
def get_desktop_page(page: str | dict):
	"""A section's page without the buttons, links, numbers, charts and steps of modules that are off."""
	from frappe.desk import desktop

	content = desktop.get_desktop_page(page)
	if not content or not get_switched_off():
		return content

	keep(content["shortcuts"], lambda row: not is_hidden(row.get("type"), row.get("link_to")))
	keep(content["quick_lists"], lambda row: not is_hidden("DocType", row.get("document_type")))
	keep(content["number_cards"], lambda row: shows_module_on("Number Card", row.get("number_card_name")))
	keep(content["charts"], lambda row: shows_module_on("Dashboard Chart", row.get("chart_name")))
	for card in content["cards"].get("items") or []:
		card["links"] = [
			link for link in card["links"] if not is_hidden(link.get("link_type"), link.get("link_to"))
		]
	keep(content["cards"], lambda card: card["links"])
	# the setup guide on Home has a step for each module
	for guide in content["onboardings"].get("items") or []:
		guide["items"] = [step for step in guide["items"] if step.get("module") not in get_hidden_modules()]
	return content


def keep(block: dict, condition) -> None:
	block["items"] = [row for row in block.get("items") or [] if condition(row)]


def shows_module_on(doctype: str, name: str) -> bool:
	"""Whether a number card or chart is about something that is still on."""
	doc = frappe.db.get_value(doctype, name, ["module", "document_type", "report_name"], as_dict=True)
	return not doc or not (
		doc.module in get_hidden_modules()
		or is_hidden("DocType", doc.document_type)
		or is_hidden("Report", doc.report_name)
	)
