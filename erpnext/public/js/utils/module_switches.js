// Leaves the modules that are off in Module Settings out of the menu and the search bar. The server sends
// what to leave out (`erpnext/setup/module_switches.py`) and only when something is off.

// menu entries of a part of a section, such as Leads in Sales
export function without_hidden_rows(sidebars, rows) {
	const kept = { ...sidebars };
	for (const [name, keys] of Object.entries(rows || {})) {
		if (!kept[name]) continue;
		const hidden = new Set(keys);
		// an entry somebody added to the menu themselves is theirs, and stays
		const items = kept[name].items.filter((item) => item.added || !hidden.has(item.key));
		kept[name] = { ...kept[name], items };
	}
	return kept;
}

function pick(values, is_shown) {
	return Object.fromEntries(Object.entries(values || {}).filter(([name, value]) => is_shown(name, value)));
}

// what the search bar looks through, without the hidden screens
export function searchable(boot, workspaces) {
	const screens = boot.switched_off.screens;
	const hidden = (kind) => new Set(screens[kind] || []);
	const [doctypes, reports, pages, dashboards, hidden_workspaces] = [
		"DocType",
		"Report",
		"Page",
		"Dashboard",
		"Workspace",
	].map(hidden);
	const shown = (names) => (names || []).filter((name) => !doctypes.has(name));

	return {
		boot: {
			user: {
				...boot.user,
				can_read: shown(boot.user.can_read),
				can_create: shown(boot.user.can_create),
				can_search: shown(boot.user.can_search),
			},
			allowed_reports: pick(boot.allowed_reports, (name) => !reports.has(name)),
			page_info: pick(boot.page_info, (name) => !pages.has(name)),
			dashboards: (boot.dashboards || []).filter((row) => !dashboards.has(row.name)),
		},
		workspaces: pick(workspaces, (slug, page) => !hidden_workspaces.has(page.name)),
	};
}

const SEARCHES = [
	"get_search_in_list",
	"get_creatables",
	"get_doctypes",
	"get_doctype_layouts",
	"get_reports",
	"get_pages",
	"get_workspaces",
	"get_dashboards",
];

// The page of a hidden section or part does not open any more, so a bookmark of it leads to Home.
export function send_hidden_pages_home(frappe) {
	const slug = (name) => name.toLowerCase().replace(/ /g, "-");
	const hidden = new Set((frappe.boot.switched_off.screens.Workspace || []).map(slug));
	const sections = Object.keys(frappe.boot.module_sidebars).map(slug);
	for (const [old, address] of Object.entries(frappe.re_route)) {
		if (hidden.has(address)) frappe.re_route[old] = "home";
	}
	for (const page of hidden) {
		for (const address of [page, ...sections.map((section) => `${section}/${page}`)]) {
			frappe.re_route[address] = "home";
		}
	}
}

export function hide_switched_off(frappe) {
	const boot = frappe.boot;
	if (!boot?.switched_off) return;

	// The desk replaces the sidebars whenever somebody rearranges the menu, so this is done on every change.
	let sidebars = without_hidden_rows(boot.module_sidebars, boot.switched_off.rows);
	Object.defineProperty(boot, "module_sidebars", {
		configurable: true,
		enumerable: true,
		get: () => sidebars,
		set(value) {
			sidebars = without_hidden_rows(value, boot.switched_off.rows);
		},
	});

	send_hidden_pages_home(frappe);

	const utils = frappe.search?.utils;
	if (!utils) return;
	for (const name of SEARCHES) {
		const search = utils[name];
		// Only the search itself sees the shorter lists. Everything else asks the same lists what the user
		// may read, and that has not changed.
		utils[name] = function (...args) {
			const less = searchable(frappe.boot, frappe.workspaces);
			const all = Object.fromEntries(Object.keys(less.boot).map((key) => [key, frappe.boot[key]]));
			const workspaces = frappe.workspaces;
			Object.assign(frappe.boot, less.boot);
			frappe.workspaces = less.workspaces;
			try {
				return search.apply(this, args);
			} finally {
				Object.assign(frappe.boot, all);
				frappe.workspaces = workspaces;
			}
		};
	}
}

if (typeof window !== "undefined" && window.frappe) hide_switched_off(window.frappe);
