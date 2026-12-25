// Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and Contributors
// License: GNU General Public License v3. See license.txt

frappe.query_reports["Employee Leave Balance"] = {
	filters: [
		{
			fieldname: "from_date",
			label: __("From Date"),
			fieldtype: "Date",
			reqd: 1,
		},
		{
			fieldname: "to_date",
			label: __("To Date"),
			fieldtype: "Date",
			reqd: 1,
		},
		{
			label: __("Company"),
			fieldname: "company",
			fieldtype: "Link",
			options: "Company",
			reqd: 1,
			default: frappe.defaults.get_user_default("Company"),
			on_change: () => {
				frappe.query_report.set_filter_value("employee", "");
			},
		},
		{
			fieldname: "department",
			label: __("Department"),
			fieldtype: "Link",
			options: "Department",
		},
		{
			fieldname: "employee",
			label: __("Employee"),
			fieldtype: "Link",
			options: "Employee",
			get_query: () => {
				return {
					filters: {
						company: frappe.query_report.get_filter_value("company"),
					},
				};
			},
		},
		{
			fieldname: "employee_status",
			label: __("Employee Status"),
			fieldtype: "Select",
			options: [
				"",
				{ value: "Active", label: __("Active") },
				{ value: "Inactive", label: __("Inactive") },
				{ value: "Suspended", label: __("Suspended") },
				{ value: "Left", label: __("Left", null, "Employee") },
			],
			default: "Active",
		},
		{
			fieldname: "consolidate_leave_types",
			label: __("Consolidate Leave Types"),
			fieldtype: "Check",
			default: 1,
			depends_on: "eval: !doc.employee",
		},
	],
	onload: () => {
		const today = frappe.datetime.now_date();

		frappe.call({
			type: "GET",
			method: "erpnext.hr.utils.get_leave_period",
			args: {
				from_date: today,
				to_date: today,
				company: frappe.defaults.get_user_default("Company"),
			},
			freeze: true,
			callback: (data) => {
				// without a leave period, the fiscal year
				const fiscal_year = erpnext.utils.get_fiscal_year(today, true);
				const period = data.message?.[0] || {
					from_date: fiscal_year[1],
					to_date: fiscal_year[2],
				};
				frappe.query_report.set_filter_value(period);
			},
		});

		const is_restricted_to_specific_employees = frappe.defaults.get_user_permissions()["Employee"];
		if (is_restricted_to_specific_employees) {
			erpnext.hr.get_current_employee().then((employee) => {
				if (employee && !frappe.query_report.get_filter_value("employee")) {
					frappe.query_report.set_filter_value("employee", employee);
				}
			});
		}
	},
};
