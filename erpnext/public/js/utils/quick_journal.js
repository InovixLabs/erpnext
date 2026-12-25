// Copyright (c) 2026, ClickNBalance and contributors
// For license information, please see license.txt

frappe.provide("erpnext.accounts");

erpnext.accounts.quick_journal = function (on_done) {
	const dialog = new frappe.ui.Dialog({
		title: __("Quick Journal"),
		size: "extra-large",
		fields: [
			{
				fieldname: "company",
				label: __("Company"),
				fieldtype: "Link",
				options: "Company",
				reqd: 1,
				default: frappe.defaults.get_user_default("Company"),
			},
			{ fieldtype: "Column Break" },
			{
				fieldname: "posting_date",
				label: __("Date"),
				fieldtype: "Date",
				reqd: 1,
				default: frappe.datetime.get_today(),
			},
			{ fieldtype: "Column Break" },
			{ fieldname: "reference_no", label: __("Reference No"), fieldtype: "Data" },
			{ fieldtype: "Section Break" },
			{ fieldname: "note", label: __("Note"), fieldtype: "Data" },
			{
				fieldname: "rows",
				fieldtype: "Table",
				label: __("Rows"),
				in_place_edit: true,
				data: [{}, {}],
				fields: [
					{
						fieldname: "account",
						label: __("Account"),
						fieldtype: "Link",
						options: "Account",
						in_list_view: 1,
						columns: 4,
						get_query: () => ({
							filters: { company: dialog.get_value("company"), is_group: 0, disabled: 0 },
						}),
					},
					{
						fieldname: "party_type",
						label: __("Party Type"),
						fieldtype: "Link",
						options: "DocType",
						in_list_view: 1,
						columns: 1,
						get_query: () => ({
							filters: { name: ["in", ["Customer", "Supplier", "Employee"]] },
						}),
					},
					{
						fieldname: "party",
						label: __("Party"),
						fieldtype: "Dynamic Link",
						options: "party_type",
						in_list_view: 1,
						columns: 2,
					},
					{
						fieldname: "debit",
						label: __("Debit"),
						fieldtype: "Currency",
						in_list_view: 1,
						columns: 1,
						onchange: () => show_difference(),
					},
					{
						fieldname: "credit",
						label: __("Credit"),
						fieldtype: "Currency",
						in_list_view: 1,
						columns: 1,
						onchange: () => show_difference(),
					},
				],
			},
			{ fieldname: "difference", fieldtype: "HTML" },
		],
		primary_action_label: __("Post"),
		primary_action: () => save(1),
		secondary_action_label: __("Save as Draft"),
		secondary_action: () => save(0),
	});

	const get_rows = () =>
		(dialog.get_value("rows") || []).filter((d) => d.account || flt(d.debit) || flt(d.credit));

	function show_difference() {
		const rows = get_rows();
		const debit = rows.reduce((sum, d) => sum + flt(d.debit), 0);
		const credit = rows.reduce((sum, d) => sum + flt(d.credit), 0);
		const difference = flt(debit - credit, 2);
		let status = "";
		if (difference) {
			const text = __("Difference {0}", [format_currency(difference)]);
			status = `<span class="indicator-pill red">${text}</span>`;
		} else if (debit) {
			status = `<span class="indicator-pill green">${__("Balanced")}</span>`;
		}
		dialog.fields_dict.difference.$wrapper.html(
			`<p class="text-right">${__("Debit")} <b>${format_currency(debit)}</b> &nbsp; ${__(
				"Credit"
			)} <b>${format_currency(credit)}</b> &nbsp; ${status}</p>`
		);
		return difference;
	}

	async function save(submit) {
		const values = dialog.get_values();
		if (!values) return;
		const rows = get_rows();
		if (rows.length < 2) {
			frappe.throw(__("Enter at least two rows."));
		}
		const name = await frappe.xcall(
			"erpnext.accounts.doctype.journal_posting_tool.journal_posting_tool.create_quick_journal",
			{ ...values, rows, submit }
		);
		dialog.hide();
		const link = frappe.utils.get_form_link("Journal Entry", name, true);
		frappe.show_alert(
			{
				message: submit ? __("{0} posted", [link]) : __("{0} saved as a draft", [link]),
				indicator: "green",
			},
			10
		);
		on_done?.(name);
	}

	dialog.show();
	show_difference();
	return dialog;
};

// menu entries of the lists that can be filled from Excel
erpnext.accounts.add_excel_import_button = function (listview, import_type) {
	if (!frappe.model.can_create("Excel Import")) return;
	listview.page.add_inner_button(__("Import from Excel"), () =>
		frappe.new_doc("Excel Import", { import_type })
	);
};
