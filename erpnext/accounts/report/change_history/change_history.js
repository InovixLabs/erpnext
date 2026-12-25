// Copyright (c) 2026, ClickNBalance and contributors
// For license information, please see license.txt

frappe.query_reports["Change History"] = {
	filters: [
		{
			fieldname: "from_date",
			label: __("From Date"),
			fieldtype: "Date",
			default: frappe.datetime.add_months(frappe.datetime.get_today(), -1),
			reqd: 1,
		},
		{
			fieldname: "to_date",
			label: __("To Date"),
			fieldtype: "Date",
			default: frappe.datetime.get_today(),
			reqd: 1,
		},
		{ fieldname: "ref_doctype", label: __("Record Type"), fieldtype: "Link", options: "DocType" },
		{
			fieldname: "docname",
			label: __("Record"),
			fieldtype: "Dynamic Link",
			options: "ref_doctype",
			depends_on: "eval:doc.ref_doctype",
		},
		{ fieldname: "user", label: __("Changed By"), fieldtype: "Link", options: "User" },
		{ fieldname: "field", label: __("Field contains"), fieldtype: "Data" },
	],
};
