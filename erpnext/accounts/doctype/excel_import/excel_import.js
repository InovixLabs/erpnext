// Copyright (c) 2026, ClickNBalance and contributors
// For license information, please see license.txt

const FINISHED = ["Posted", "Saved as Drafts"];
const RUNNING = ["Checking", "Posting"];

frappe.ui.form.on("Excel Import", {
	setup(frm) {
		frappe.realtime.on("excel_import_done", (data) => {
			if (data.name === frm.doc.name) frm.reload_doc();
		});
	},

	refresh(frm) {
		frm.disable_save();
		const finished = FINISHED.includes(frm.doc.status);
		["import_type", "company", "import_file"].forEach((field) =>
			frm.set_df_property(field, "read_only", finished || RUNNING.includes(frm.doc.status) ? 1 : 0)
		);
		frm.trigger("show_template");
		show_summary(frm);
		show_issues(frm);
		show_created(frm);
		add_buttons(frm);
	},

	import_type: (frm) => frm.trigger("changed"),
	company: (frm) => frm.trigger("changed"),
	import_file: (frm) => frm.trigger("changed"),

	changed(frm) {
		frm.trigger("show_template");
		add_buttons(frm);
	},

	async show_template(frm) {
		const wrapper = frm.get_field("template_html").$wrapper.empty();
		const { import_type, company } = frm.doc;
		if (!import_type || !company) {
			wrapper.html(`<p class="text-muted">${__("Choose what you are importing and the company.")}</p>`);
			return;
		}
		const info = await frappe.xcall("erpnext.accounts.doctype.excel_import.excel_import.get_columns", {
			import_type,
			company,
		});
		if (import_type !== frm.doc.import_type) return;
		frm.import_info = info;
		const required = info.columns.filter((c) => c.required).map((c) => frappe.utils.escape_html(c.label));
		wrapper.empty().append(
			$(`<p>${__("Required columns")}: <b>${required.join(", ")}</b></p>`),
			$(
				`<button class="btn btn-default btn-sm mb-4">${__("Download Template with Sample")}</button>`
			).on("click", () =>
				open_url_post(
					"/api/method/erpnext.accounts.doctype.excel_import.excel_import.download_template",
					{ import_type, company }
				)
			)
		);
		add_buttons(frm);
	},
});

function add_buttons(frm) {
	frm.clear_custom_buttons();
	frm.page.clear_primary_action();
	const { doc } = frm;
	if (FINISHED.includes(doc.status)) {
		frm.page.set_primary_action(__("New Import"), () =>
			frappe.new_doc("Excel Import", { import_type: doc.import_type, company: doc.company })
		);
		return;
	}
	if (RUNNING.includes(doc.status) || !doc.import_file || !doc.import_type || !doc.company) return;

	if (doc.status === "Ready" && !frm.is_dirty()) {
		const submittable = frm.import_info?.submittable;
		frm.page.set_primary_action(submittable ? __("Post") : __("Import"), () => post(frm, true));
		if (submittable) frm.add_custom_button(__("Save as Drafts"), () => post(frm, false));
		frm.add_custom_button(__("Check Again"), () => check(frm));
	} else {
		frm.page.set_primary_action(__("Check File"), () => check(frm));
	}
}

async function check(frm) {
	if (frm.is_dirty() || frm.is_new()) await frm.save();
	await run(frm, "check_file", {}, __("Checking the file..."));
	if (frm.doc.status === "Ready") {
		frappe.show_alert({ message: __("No problems found. The file is ready."), indicator: "green" });
	}
}

function post(frm, submit) {
	const count = frm.doc.record_count;
	const message = submit
		? __("Post {0} records now?", [count])
		: __("Save {0} records as drafts? You can review and post them later.", [count]);
	frappe.confirm(message, () => run(frm, "post", { submit: submit ? 1 : 0 }, __("Saving...")));
}

async function run(frm, method, args, freeze_message) {
	const r = await frm.call({ method, doc: frm.doc, args, freeze: true, freeze_message });
	if (r.message?.background) {
		frappe.show_alert(
			__("This is a large file, so it is running in the background. This page will update.")
		);
	}
	await frm.reload_doc();
}

function show_summary(frm) {
	const [text, color] = {
		Draft: [__("Press Check File. Nothing is saved while checking."), "blue"],
		Checking: [__("Checking the file..."), "blue"],
		"Has Errors": [
			__("Nothing was saved. Fix the problems below in Excel, attach the file again and check it."),
			"red",
		],
		Ready: [__("No problems found. You can post now."), "green"],
		Posting: [__("Posting..."), "blue"],
		Posted: [__("All records were saved."), "green"],
		"Saved as Drafts": [__("All records were saved as drafts."), "green"],
		Failed: [
			__(
				"The import stopped because of a system error. Nothing was saved. Ask your administrator to open the Error Log."
			),
			"red",
		],
	}[frm.doc.status || "Draft"];
	frm.get_field("summary_html").$wrapper.html(
		`<p class="bold text-${{ red: "danger", green: "success" }[color] || "muted"}">${text}</p>`
	);

	const amounts = ["Journal Entries", "Opening Balances"].includes(frm.doc.import_type);
	frm.toggle_display(["total_debit", "total_credit"], amounts && frm.doc.record_count);
	frm.toggle_display(["record_count", "error_count"], (frm.doc.status || "Draft") !== "Draft");
}

function show_issues(frm) {
	const esc = (text) => frappe.utils.escape_html(text || "").replace(/\n/g, "<br>");
	const rows = (frm.doc.issues || [])
		.map(
			(d) => `<tr>
				<td class="text-nowrap">${esc(d.row_no)}</td>
				<td>${esc(d.record)}</td>
				<td>${esc(d.column_name)}</td>
				<td>${esc(d.problem)}</td>
				<td>${esc(d.solution)}</td>
			</tr>`
		)
		.join("");
	frm.get_field("issues_html").$wrapper.html(`
		<div class="table-responsive"><table class="table table-bordered">
			<thead><tr>
				<th>${__("Excel Row")}</th><th>${__("Record")}</th><th>${__("Column")}</th>
				<th style="width: 35%">${__("Problem")}</th><th style="width: 35%">${__("How to fix it")}</th>
			</tr></thead>
			<tbody>${rows}</tbody>
		</table></div>`);
}

function show_created(frm) {
	const records = JSON.parse(frm.doc.created_records || "[]");
	const links = records
		.slice(0, 200)
		.map(([doctype, name]) => `<li>${frappe.utils.get_form_link(doctype, name, true)}</li>`)
		.join("");
	const more = records.length > 200 ? `<p>${__("and {0} more", [records.length - 200])}</p>` : "";
	frm.get_field("created_html").$wrapper.html(`<ul>${links}</ul>${more}`);
}
