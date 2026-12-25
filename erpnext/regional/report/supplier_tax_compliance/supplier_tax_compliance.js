// Copyright (c) 2026, ClickNBalance and contributors
// For license information, please see license.txt

frappe.query_reports["Supplier Tax Compliance"] = {
	filters: [
		{
			fieldname: "supplier_group",
			label: __("Supplier Group"),
			fieldtype: "Link",
			options: "Supplier Group",
		},
		{
			fieldname: "vat_status",
			label: __("Tax Status"),
			fieldtype: "Link",
			options: "VAT Registration Status",
		},
		{ fieldname: "only_problems", label: __("Only suppliers that need attention"), fieldtype: "Check" },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (column.fieldname === "status" && data) {
			value = `<span class="indicator-pill ${data.problems ? "orange" : "green"}">${value}</span>`;
		}
		return value;
	},
};
