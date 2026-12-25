// Copyright (c) 2026, ClickNBalance and contributors
// For license information, please see license.txt

frappe.ui.form.on("VAT Deduction Certificate", {
	setup(frm) {
		frm.set_query("invoice", "items", () => ({
			filters: {
				docstatus: 1,
				company: frm.doc.company,
				...(is_issued(frm) ? { supplier: frm.doc.supplier } : { customer: frm.doc.customer }),
			},
		}));
	},

	refresh(frm) {
		frm.trigger("set_mode");
	},

	certificate_type(frm) {
		frm.clear_table("items");
		frm.refresh_field("items");
		frm.trigger("set_mode");
	},

	set_mode(frm) {
		frm.toggle_reqd("supplier", is_issued(frm));
		frm.toggle_reqd(["customer", "certificate_no"], !is_issued(frm));
		// our own deduction comes from the invoice; the customer's comes from their certificate
		frm.fields_dict.items.grid.update_docfield_property(
			"vds_amount",
			"read_only",
			is_issued(frm) ? 1 : 0
		);
	},

	get_invoices(frm) {
		return frm.call({ method: "fetch_invoices", doc: frm.doc, freeze: true }).then(() => {
			frm.refresh_fields();
			frm.dirty();
		});
	},
});

frappe.ui.form.on("VAT Deduction Certificate Item", {
	items_add(frm, cdt, cdn) {
		frappe.model.set_value(
			cdt,
			cdn,
			"reference_doctype",
			is_issued(frm) ? "Purchase Invoice" : "Sales Invoice"
		);
	},
});

const is_issued = (frm) => frm.doc.certificate_type === "Issued to Supplier";
