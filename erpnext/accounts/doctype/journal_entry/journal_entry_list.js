frappe.listview_settings["Journal Entry"] = {
	add_fields: ["voucher_type", "posting_date", "total_debit", "company", "remark", "reversal_of"],
	get_indicator: function (doc) {
		if (doc.docstatus === 1) {
			if (doc.reversal_of && doc.voucher_type == "Exchange Rate Revaluation") {
				return [__("Reversal Of Exchange Rate Revaluation"), "blue"];
			}
			return [__(doc.voucher_type), "blue", `voucher_type,=,${doc.voucher_type}`];
		}
	},
	onload(listview) {
		if (frappe.model.can_create("Journal Entry")) {
			listview.page.add_inner_button(__("Quick Journal"), () =>
				erpnext.accounts.quick_journal(() => listview.refresh())
			);
		}
		erpnext.accounts.add_excel_import_button(listview, "Journal Entries");
		if (frappe.model.can_read("Journal Posting Tool")) {
			listview.page.add_inner_button(__("Post Journals"), () =>
				frappe.set_route("Form", "Journal Posting Tool")
			);
		}
	},
};
