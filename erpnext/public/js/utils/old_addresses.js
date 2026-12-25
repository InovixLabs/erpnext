// Pages that have a new name since the menu was reorganised. Bookmarks and links in old emails keep
// working: a page on its own is sent to its new address, and an old section name in front of a
// document (/desk/quality/quality-goal) is taken off by the router like any module name.
export const NEW_ADDRESSES = {
	accounting: "accounts",
	selling: "sales",
	buying: "purchases",
	"hr-setup": "employees",
	setup: "settings",
	"clicknbalance-settings": "settings",
	portal: "settings",
	"query-report/Vendor Tax Compliance": "query-report/Supplier Tax Compliance",
	"query-report/Vendor%20Tax%20Compliance": "query-report/Supplier Tax Compliance",
	"accounts/query-report/Vendor%20Tax%20Compliance": "query-report/Supplier Tax Compliance",
};

// sidebars whose name was not their module's name
export const OLD_SECTIONS = ["quality"];

export function keep_old_addresses(frappe) {
	for (const [old, address] of Object.entries(NEW_ADDRESSES)) {
		frappe.re_route[old] = address;
	}

	const setup_shell_routes = frappe.router.setup_shell_routes;
	frappe.router.setup_shell_routes = function () {
		setup_shell_routes.call(this);
		OLD_SECTIONS.forEach((section) => this.module_slugs.add(section));
	};
}

if (typeof window !== "undefined" && window.frappe?.router) keep_old_addresses(window.frappe);
