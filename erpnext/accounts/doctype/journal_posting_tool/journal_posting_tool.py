# Copyright (c) 2026, ClickNBalance and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt

from erpnext.accounts.doctype.error_guide.error_guide import find_solution, get_error_text

LIMIT = 500


class JournalPostingTool(Document):
	pass


@frappe.whitelist()
def get_drafts(
	company: str,
	from_date: str | None = None,
	to_date: str | None = None,
	voucher_type: str | None = None,
	created_by: str | None = None,
	reference: str | None = None,
):
	"""Draft journals that match the filters, oldest first."""
	filters = [["docstatus", "=", 0], ["company", "=", company]]
	if from_date:
		filters.append(["posting_date", ">=", from_date])
	if to_date:
		filters.append(["posting_date", "<=", to_date])
	if voucher_type:
		filters.append(["voucher_type", "=", voucher_type])
	if created_by:
		filters.append(["owner", "=", created_by])

	or_filters = None
	if reference:
		or_filters = [[f, "like", f"%{reference}%"] for f in ("name", "cheque_no", "user_remark", "title")]

	return frappe.get_list(
		"Journal Entry",
		filters=filters,
		or_filters=or_filters,
		fields=[
			"name",
			"posting_date",
			"voucher_type",
			"title",
			"user_remark",
			"cheque_no",
			"total_debit",
			"total_credit",
			"owner",
		],
		order_by="posting_date, creation",
		limit=LIMIT,
	)


@frappe.whitelist(methods=["POST"])
def check_journals(names: str | list[str]):
	"""Try to post each journal and undo it. Returns the problem and solution for each."""
	results = submit_each(names)
	frappe.db.rollback()
	return results


@frappe.whitelist(methods=["POST"])
def post_journals(names: str | list[str]):
	"""Post each journal. One that fails stays a draft and does not stop the others."""
	return submit_each(names)


def submit_each(names):
	names = frappe.parse_json(names)
	if len(names) > LIMIT:
		frappe.throw(_("Choose at most {0} journals at a time.").format(LIMIT))

	results = []
	for index, name in enumerate(names):
		savepoint = f"post_journal_{index}"
		before = len(frappe.local.message_log)
		frappe.db.savepoint(savepoint)
		try:
			doc = frappe.get_doc("Journal Entry", name)
			doc.check_permission("submit")
			if doc.docstatus != 0:
				raise frappe.ValidationError(_("This journal is not a draft any more."))
			doc._submit()
			results.append({"name": name, "ok": True})
		except Exception as e:
			frappe.db.rollback(save_point=savepoint)
			problem = get_error_text(e, frappe.local.message_log[before:])
			results.append(
				{"name": name, "ok": False, "problem": problem, "solution": find_solution(problem)}
			)
		finally:
			del frappe.local.message_log[before:]
	return results


@frappe.whitelist(methods=["POST"])
def create_quick_journal(
	company: str,
	posting_date: str,
	rows: str | list[dict],
	note: str | None = None,
	reference_no: str | None = None,
	reference_date: str | None = None,
	submit: bool = False,
):
	"""Create a journal from the short form."""
	doc = frappe.new_doc("Journal Entry")
	doc.update(
		{
			"company": company,
			"posting_date": posting_date,
			"voucher_type": "Journal Entry",
			"user_remark": note,
			"cheque_no": reference_no,
			"cheque_date": reference_date or (posting_date if reference_no else None),
		}
	)
	cost_center = frappe.get_cached_value("Company", company, "cost_center")
	for row in frappe.parse_json(rows):
		doc.append(
			"accounts",
			{
				"account": row.get("account"),
				"party_type": row.get("party_type"),
				"party": row.get("party"),
				"debit_in_account_currency": flt(row.get("debit")),
				"credit_in_account_currency": flt(row.get("credit")),
				"user_remark": row.get("note"),
				"cost_center": row.get("cost_center") or cost_center,
			},
		)
	doc.insert()
	if cint(submit):
		doc.submit()
	return doc.name
