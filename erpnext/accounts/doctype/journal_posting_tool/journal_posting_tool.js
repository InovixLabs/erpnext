// Copyright (c) 2026, ClickNBalance and contributors
// For license information, please see license.txt

const METHOD = "erpnext.accounts.doctype.journal_posting_tool.journal_posting_tool";
const FILTERS = ["company", "voucher_type", "from_date", "to_date", "created_by", "reference"];

frappe.ui.form.on("Journal Posting Tool", {
	async onload(frm) {
		await frappe.model.with_doctype("Journal Entry");
		const { options } = frappe.meta.get_docfield("Journal Entry", "voucher_type");
		frm.set_df_property("voucher_type", "options", ["", ...options.split("\n").filter(Boolean)]);
		if (!frm.doc.company) frm.set_value("company", frappe.defaults.get_user_default("Company"));
	},

	refresh(frm) {
		frm.disable_save();
		// the name this screen has in the menu
		frm.page.set_title(__("Post Journals"));
		frappe.utils.set_title(__("Post Journals"));
		frm.selected = new Set();
		frm.results = {};
		frm.trigger("load_journals");
	},

	async load_journals(frm) {
		if (!frm.doc.company) return;
		const args = Object.fromEntries(FILTERS.map((f) => [f, frm.doc[f] || null]));
		frm.journals = await frappe.xcall(`${METHOD}.get_drafts`, args);
		const names = new Set(frm.journals.map((d) => d.name));
		frm.selected = new Set([...frm.selected].filter((name) => names.has(name)));
		render(frm);
	},
});

FILTERS.forEach((field) =>
	frappe.ui.form.on("Journal Posting Tool", field, (frm) => frm.trigger("load_journals"))
);

function render(frm) {
	const wrapper = frm.get_field("journals_html").$wrapper.empty();
	set_actions(frm);
	const failed = Object.values(frm.results).filter(
		(r) => !r.ok && !frm.journals.some((d) => d.name === r.name)
	);
	if (!frm.journals.length && !failed.length) {
		wrapper.html(`<p class="text-muted">${__("No draft journals match these filters.")}</p>`);
		return;
	}

	const esc = frappe.utils.escape_html;
	const currency = frappe.get_doc(":Company", frm.doc.company)?.default_currency;
	const rows = frm.journals
		.map((d) => {
			const result = frm.results[d.name];
			let status = `<span class="text-muted">${__("Not checked")}</span>`;
			if (result?.ok) status = `<span class="indicator-pill green">${__("Ready")}</span>`;
			if (result && !result.ok) {
				status = `<span class="indicator-pill red">${__("Has a problem")}</span>
					<div class="mt-2">${esc(result.problem)}</div>
					${result.solution ? `<div class="mt-1"><b>${__("How to fix it")}:</b> ${esc(result.solution)}</div>` : ""}`;
			}
			return `<tr>
				<td><input type="checkbox" data-name="${esc(d.name)}" ${frm.selected.has(d.name) ? "checked" : ""}></td>
				<td class="text-nowrap">${frappe.utils.get_form_link("Journal Entry", d.name, true)}</td>
				<td class="text-nowrap">${frappe.datetime.str_to_user(d.posting_date)}</td>
				<td>${esc(d.user_remark || d.title || "")}</td>
				<td>${esc(frappe.user.full_name(d.owner))}</td>
				<td class="text-right text-nowrap">${format_currency(d.total_debit, currency)}</td>
				<td style="min-width: 220px">${status}</td>
			</tr>`;
		})
		.join("");

	wrapper.html(`
		<p class="selection-total"></p>
		<div class="table-responsive"><table class="table table-bordered">
			<thead><tr>
				<th><input type="checkbox" class="select-all" aria-label="${__("Select all")}"></th>
				<th>${__("Journal")}</th><th>${__("Date")}</th><th>${__("Note")}</th>
				<th>${__("Created By")}</th><th class="text-right">${__("Amount")}</th>
				<th>${__("Check")}</th>
			</tr></thead>
			<tbody>${rows}</tbody>
		</table></div>`);

	wrapper.on("change", "input[data-name]", (e) => {
		const { name } = e.target.dataset;
		e.target.checked ? frm.selected.add(name) : frm.selected.delete(name);
		update_selection(frm, wrapper, currency);
	});
	wrapper.on("change", ".select-all", (e) => {
		frm.selected = new Set(e.target.checked ? frm.journals.map((d) => d.name) : []);
		wrapper.find("input[data-name]").prop("checked", e.target.checked);
		update_selection(frm, wrapper, currency);
	});
	update_selection(frm, wrapper, currency);
}

function update_selection(frm, wrapper, currency) {
	const chosen = frm.journals.filter((d) => frm.selected.has(d.name));
	const total = chosen.reduce((sum, d) => sum + flt(d.total_debit), 0);
	wrapper
		.find(".selection-total")
		.html(
			__("{0} of {1} journals selected. Total {2}.", [
				chosen.length,
				frm.journals.length,
				format_currency(total, currency),
			])
		);
	wrapper.find(".select-all").prop("checked", chosen.length && chosen.length === frm.journals.length);
	set_actions(frm);
}

function set_actions(frm) {
	frm.clear_custom_buttons();
	frm.page.clear_primary_action();
	if (!frm.selected.size) return;
	frm.add_custom_button(__("Check Selected"), () => run(frm, "check_journals"));
	frm.page.set_primary_action(__("Post Selected"), () =>
		frappe.confirm(__("Post {0} journals now?", [frm.selected.size]), () => run(frm, "post_journals"))
	);
}

async function run(frm, method) {
	const results = await frappe.xcall(`${METHOD}.${method}`, { names: [...frm.selected] }, "POST", {
		freeze: true,
		freeze_message: method === "post_journals" ? __("Posting...") : __("Checking..."),
	});
	results.forEach((r) => (frm.results[r.name] = r));
	const good = results.filter((r) => r.ok).length;
	const bad = results.length - good;
	const text =
		method === "post_journals"
			? __("{0} posted, {1} not posted.", [good, bad])
			: __("{0} ready, {1} with a problem.", [good, bad]);
	frappe.show_alert({ message: text, indicator: bad ? "orange" : "green" }, 10);
	if (method === "post_journals") await frm.trigger("load_journals");
	else render(frm);
}
