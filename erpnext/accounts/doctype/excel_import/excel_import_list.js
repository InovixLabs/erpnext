// Copyright (c) 2026, ClickNBalance and contributors
// For license information, please see license.txt

frappe.listview_settings["Excel Import"] = {
	get_indicator(doc) {
		const color = {
			"Has Errors": "red",
			Failed: "red",
			Ready: "blue",
			Posted: "green",
			"Saved as Drafts": "green",
			Checking: "orange",
			Posting: "orange",
		}[doc.status];
		return [__(doc.status), color || "gray", `status,=,${doc.status}`];
	},
};
