// Copyright (c) 2026, ClickNBalance and contributors
// For license information, please see license.txt

frappe.ui.form.on("Bangladesh Tax Settings", {
	setup(frm) {
		frm.meta.fields
			.filter((df) => df.options === "Account")
			.forEach((df) =>
				frm.set_query(df.fieldname, () => ({ filters: { company: frm.doc.company, is_group: 0 } }))
			);
	},

	refresh(frm) {
		if (frm.is_new()) {
			frm.set_intro(
				__(
					"Choose the company and press Set Up Taxes. It creates the missing accounts, VAT templates and TDS categories. Nothing that exists is changed."
				)
			);
			// a custom button, because Save takes the main place as soon as a field is filled in
			frm.add_custom_button(__("Set Up Taxes"), () => first_setup(frm)).addClass("btn-primary");
			return;
		}
		frm.set_intro(
			__("The rates that came with the setup are starting values. Confirm them with your tax adviser.")
		);
		frm.add_custom_button(__("Add Missing Templates"), () => add_missing(frm));
		if (frm.doc.use_psr_rule) {
			frm.add_custom_button(__("Update PSR Missing Rates"), () => update_rates(frm));
		}
		if (frappe.model.can_read("Salary Structure")) {
			frm.add_custom_button(__("Set Up Payroll"), () => set_up_payroll(frm));
		}
		[
			["VDS Rates", "VDS Service"],
			["TDS Rates", "Tax Withholding Category"],
			["Business Tax Profiles", "Business Tax Profile"],
			["Sales VAT Templates", "Sales Taxes and Charges Template"],
			["Purchase VAT Templates", "Purchase Taxes and Charges Template"],
		].forEach(([label, doctype]) =>
			frm.add_custom_button(__(label), () => frappe.set_route("List", doctype), __("Edit Rates"))
		);
	},
});

async function set_up_payroll(frm) {
	const created = await frappe.xcall(
		"erpnext.regional.bangladesh.payroll.setup_company_payroll",
		{ company: frm.doc.company },
		"POST",
		{ freeze: true, freeze_message: __("Setting up payroll...") }
	);
	show_created(
		__("Payroll Setup"),
		created,
		__("The salary structure and the tax slabs are drafts. Review the amounts and submit them.")
	);
}

function show_created(title, records, note) {
	const links = records.map((d) => `<li>${frappe.utils.get_form_link(d.doctype, d.name, true)}</li>`);
	frappe.msgprint({
		title,
		message: links.length
			? `${__("Created")}:<ul>${links.join("")}</ul>${note || ""}`
			: __("Everything was already there."),
	});
}

async function first_setup(frm) {
	if (!frm.doc.company) frappe.throw(__("Choose the company first."));
	const company = await frappe.xcall(
		"erpnext.regional.doctype.bangladesh_tax_settings.bangladesh_tax_settings.setup_for_company",
		{ company: frm.doc.company, profile: frm.doc.business_tax_profile },
		"POST",
		{ freeze: true, freeze_message: __("Setting up taxes...") }
	);
	frappe.model.clear_doc(frm.doctype, frm.docname);
	frappe.set_route("Form", "Bangladesh Tax Settings", company);
}

async function add_missing(frm) {
	const r = await frm.call({ method: "create_tax_setup", doc: frm.doc, freeze: true });
	await frm.reload_doc();
	show_created(__("Tax Setup"), r.message || []);
}

function update_rates(frm) {
	frappe.prompt(
		{
			fieldname: "from_date",
			label: __("Change rates that start on or after"),
			fieldtype: "Date",
			reqd: 1,
			default: frappe.boot.current_fiscal_year?.[1],
			description: __("Each PSR Missing rate becomes the normal rate plus {0}%.", [
				frm.doc.psr_missing_surcharge,
			]),
		},
		async ({ from_date }) => {
			const count = await frappe.xcall(
				"erpnext.regional.doctype.bangladesh_tax_settings.bangladesh_tax_settings.recalculate_psr_missing_rates",
				{ company: frm.doc.company, from_date }
			);
			frappe.show_alert({ message: __("{0} TDS categories updated", [count]), indicator: "green" });
		},
		__("Update PSR Missing Rates"),
		__("Update")
	);
}
