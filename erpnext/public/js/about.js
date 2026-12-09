// ClickNBalance's own About dialog, in place of Frappe's (Help menu > About).
frappe.provide("frappe.ui.misc");

frappe.ui.misc.about = function () {
	if (!frappe.ui.misc.about_dialog) {
		const dialog = new frappe.ui.Dialog({ title: __("About") });
		const version = frappe.boot.versions?.erpnext;
		$(dialog.body).html(
			`<div class="flex flex-col items-center gap-3 py-4">
				<img src="/assets/erpnext/images/clicknbalance-logo.svg" alt="ClickNBalance" style="max-width: 260px">
				${version ? `<p class="text-muted m-0">${__("Version {0}", [version])}</p>` : ""}
			</div>`
		);
		frappe.ui.misc.about_dialog = dialog;
	}
	frappe.ui.misc.about_dialog.show();
};
