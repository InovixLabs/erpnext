// Copyright (c) 2026, Inovix Labs and contributors
// For license information, please see license.txt

frappe.ui.form.on("Module Settings", {
	after_save() {
		// the menu is sent once, when the page loads
		frappe.show_alert({ message: __("Saved. Updating the menu…"), indicator: "green" });
		setTimeout(() => window.location.reload(), 1000);
	},
});
