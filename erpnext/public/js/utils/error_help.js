// Copyright (c) 2026, ClickNBalance and contributors
// For license information, please see license.txt

// Adds the cause and the fix of a known error under the message, from the Error Guide.

const original = frappe.msgprint;

frappe.msgprint = function (msg, ...rest) {
	const dialog = original.call(this, msg, ...rest);
	const data = parse(msg);
	if (dialog && data?.message && (data.raise_exception || data.indicator === "red")) {
		show_help(dialog, data.message);
	}
	return dialog;
};
window.msgprint = frappe.msgprint;

function parse(msg) {
	if (typeof msg === "string" && msg.startsWith("{")) {
		try {
			return JSON.parse(msg);
		} catch {
			return null;
		}
	}
	return $.isPlainObject(msg) && typeof msg.message === "string" ? msg : null;
}

async function show_help(dialog, message) {
	const place = $(`<div class="error-guide"></div>`).appendTo(dialog.msg_area);
	let guide;
	try {
		const r = await fetch("/api/method/erpnext.accounts.doctype.error_guide.error_guide.get_help", {
			method: "POST",
			headers: { "Content-Type": "application/json", "X-Frappe-CSRF-Token": frappe.csrf_token },
			body: JSON.stringify({ message: message.slice(0, 5000) }),
		});
		guide = r.ok ? (await r.json()).message : null;
	} catch {
		return; // help is extra: never raise a second error about it
	}
	if (!guide || !place.closest("body").length) return;
	render(place, guide, frappe.boot.lang === "bn" && guide.solution_bn ? "bn" : "en");
}

function render(place, guide, lang) {
	const esc = frappe.utils.escape_html;
	const bangla = lang === "bn";
	const text = bangla
		? [guide.cause_bn, guide.solution_bn, "কেন হলো", "সমাধান", "English"]
		: [guide.cause, guide.solution, __("Why it happened"), __("How to fix it"), "বাংলা"];
	place.html(`
		<div class="mt-4 p-3 rounded" style="background: var(--subtle-fg); border: 1px solid var(--border-color)">
			<div class="mb-1"><b>${text[2]}</b></div>
			<div class="mb-3">${esc(text[0] || "")}</div>
			<div class="mb-1"><b>${text[3]}</b></div>
			<div>${esc(text[1] || "")}</div>
			<div class="mt-3 actions"></div>
		</div>`);
	const actions = place.find(".actions");
	if (guide.action_route) {
		$(`<button class="btn btn-default btn-xs mr-2">${esc(__(guide.action_label || "Open"))}</button>`)
			.appendTo(actions)
			.on("click", () => {
				frappe.hide_msgprint(true);
				frappe.set_route(guide.action_route.split("/"));
			});
	}
	if (guide.solution_bn) {
		$(`<button class="btn btn-default btn-xs">${text[4]}</button>`)
			.appendTo(actions)
			.on("click", () => render(place, guide, bangla ? "en" : "bn"));
	}
}
