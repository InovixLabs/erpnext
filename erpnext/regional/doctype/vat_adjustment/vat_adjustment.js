// Copyright (c) 2026, ClickNBalance and contributors
// For license information, please see license.txt

frappe.ui.form.on("VAT Adjustment", {
	setup(frm) {
		frm.set_query("account", "adjustments", () => ({
			filters: { company: frm.doc.company, is_group: 0 },
		}));
	},

	onload(frm) {
		if (frm.is_new() && !frm.doc.from_date) frm.trigger("company");
	},

	refresh(frm) {
		show_warnings(frm);
		if (frm.doc.docstatus !== 1) return;
		frm.add_custom_button(__("VAT Return Summary"), () =>
			frappe.set_route("query-report", "VAT Return Summary", {
				company: frm.doc.company,
				from_date: frm.doc.from_date,
				to_date: frm.doc.to_date,
			})
		);
		if (frm.doc.net_payable && !frm.doc.payment_entry) {
			frm.add_custom_button(__("Record Treasury Payment"), () => pay(frm)).addClass("btn-primary");
		}
	},

	async company(frm) {
		if (!frm.doc.company || frm.doc.docstatus) return;
		const period = await frappe.xcall(
			"erpnext.regional.doctype.vat_adjustment.vat_adjustment.get_next_period",
			{
				company: frm.doc.company,
			}
		);
		frm.set_value(period);
	},

	async get_balances(frm) {
		await frm.call({ method: "get_balances", doc: frm.doc, freeze: true });
		frm.refresh_fields();
		frm.dirty();
		show_warnings(frm);
	},
});

function show_warnings(frm) {
	const warnings = frm.doc.__onload?.warnings || [];
	frm.toggle_display("s4", warnings.length > 0);
	frm.get_field("warnings").$wrapper.html(
		`<ul>${warnings.map((w) => `<li class="mb-2">${w}</li>`).join("")}</ul>`
	);
}

function pay(frm) {
	frappe.prompt(
		[
			{
				fieldname: "bank_account",
				label: __("Paid From"),
				fieldtype: "Link",
				options: "Account",
				reqd: 1,
				get_query: () => ({
					filters: {
						company: frm.doc.company,
						is_group: 0,
						account_type: ["in", ["Bank", "Cash"]],
					},
				}),
			},
			{
				fieldname: "posting_date",
				label: __("Payment Date"),
				fieldtype: "Date",
				reqd: 1,
				default: frappe.datetime.get_today(),
			},
			{ fieldname: "challan_no", label: __("Challan No"), fieldtype: "Data", reqd: 1 },
		],
		async (values) => {
			const r = await frm.call({
				method: "create_treasury_payment",
				doc: frm.doc,
				args: values,
				freeze: true,
			});
			frappe.set_route("Form", "Journal Entry", r.message);
		},
		__("Record Treasury Payment of {0}", [format_currency(frm.doc.net_payable)]),
		__("Create Draft")
	);
}
