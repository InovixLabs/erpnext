# Copyright (c) 2026, ClickNBalance and contributors
# For license information, please see license.txt

import hashlib
import json

import frappe
from frappe import _
from frappe.core.doctype.file.utils import find_file_by_url
from frappe.model.document import Document
from frappe.utils import now_datetime

from erpnext.accounts.excel_import.base import build_template, read_file
from erpnext.accounts.excel_import.handlers import get_handler

BACKGROUND_ROWS = 200
FINISHED = ("Posted", "Saved as Drafts")


class ExcelImport(Document):
	def validate(self):
		before = self.get_doc_before_save()
		if before and before.status in FINISHED:
			if any(self.get(f) != before.get(f) for f in ("import_type", "company", "import_file")):
				frappe.throw(_("This import is finished. Create a new one."))
		elif before and any(self.get(f) != before.get(f) for f in ("import_type", "company", "import_file")):
			self.reset_result()

	def reset_result(self):
		self.update(
			{
				"status": "Draft",
				"record_count": 0,
				"error_count": 0,
				"total_debit": 0,
				"total_credit": 0,
				"checked_hash": None,
			}
		)
		self.set("issues", [])

	@frappe.whitelist()
	def check_file(self):
		"""Try the whole import and undo it, then list every problem."""
		self.check_permission("write")
		return self.start("Checking", post=False, submit=True)

	@frappe.whitelist()
	def post(self, submit: bool = True):
		"""Post all records, or none of them if any has a problem."""
		self.check_permission("write")
		if self.status != "Ready":
			frappe.throw(_("Check the file first. It can be posted when it has no problems."))
		return self.start("Posting", post=True, submit=frappe.utils.cint(submit))

	def start(self, status, post, submit):
		if self.status in FINISHED:
			frappe.throw(_("This import is finished. Create a new one."))
		if self.status in ("Checking", "Posting"):
			frappe.throw(_("This file is already being processed."))
		if not self.import_file:
			frappe.throw(_("Attach the filled Excel file first."))

		handler = get_handler(self.import_type, self.company, submit)
		self.check_create_permission(handler)
		rows, unknown = read_file(self.get_content(), handler)
		if not rows:
			frappe.throw(_("The file has no rows to import."))
		if unknown:
			frappe.msgprint(
				_("These columns are not in the template and were ignored: {0}").format(", ".join(unknown)),
				indicator="orange",
			)

		if len(rows) <= BACKGROUND_ROWS:
			process(self.name, post, submit)
			return {"background": False}

		self.db_set("status", status)
		frappe.enqueue(
			process,
			name=self.name,
			post=post,
			submit=submit,
			queue="long",
			timeout=3600,
			job_id=f"excel_import::{self.name}",
			deduplicate=True,
			enqueue_after_commit=True,
		)
		return {"background": True}

	def check_create_permission(self, handler):
		frappe.has_permission(handler.doctype, "create", throw=True)
		if handler.submit:
			frappe.has_permission(handler.doctype, "submit", throw=True)
		frappe.has_permission("Company", doc=self.company, throw=True)

	def get_content(self):
		file = find_file_by_url(self.import_file)
		if not file:
			frappe.throw(_("The attached file was not found. Attach it again."))
		return file.get_content(encodings=[])

	def get_hash(self):
		content = self.get_content()
		content = content.encode() if isinstance(content, str) else content
		return hashlib.sha256(content + f"{self.import_type}|{self.company}".encode()).hexdigest()


def process(name, post, submit=True):
	"""Run one check or posting. The check always rolls back, and so does a posting that finds a problem."""
	doc = frappe.get_doc("Excel Import", name)
	digest = doc.get_hash()
	if post and digest != doc.checked_hash:
		frappe.throw(_("The file changed after it was checked. Check it again."))

	handler = get_handler(doc.import_type, doc.company, submit)
	rows, _unknown = read_file(doc.get_content(), handler)
	try:
		created, issues, count = handler.run(rows, dry_run=not post)
	except Exception:
		frappe.db.rollback()
		frappe.log_error(
			title=f"Excel Import {name} failed", reference_doctype="Excel Import", reference_name=name
		)
		doc.reload()
		doc.db_set("status", "Failed", commit=True)
		notify(doc)
		if not frappe.job:
			raise
		return

	kept = post and not issues
	if not kept:
		frappe.db.rollback()

	doc.reload()
	doc.update(
		{
			"record_count": count,
			"error_count": len(issues),
			"total_debit": getattr(handler, "total_debit", 0),
			"total_credit": getattr(handler, "total_credit", 0),
			"checked_hash": digest,
		}
	)
	doc.set("issues", issues)
	if issues:
		doc.status = "Has Errors"
	elif not post:
		doc.status = "Ready"
	else:
		doc.status = "Posted" if handler.submit or not handler.submittable else "Saved as Drafts"
		doc.posted_on = now_datetime()
		doc.created_records = json.dumps(created)
	doc.flags.ignore_permissions = True
	doc.save()
	notify(doc)


def notify(doc):
	frappe.publish_realtime(
		"excel_import_done", {"name": doc.name}, user=frappe.session.user, after_commit=True
	)


@frappe.whitelist()
def download_template(import_type: str, company: str):
	frappe.has_permission("Excel Import", "create", throw=True)
	frappe.has_permission("Company", doc=company, throw=True)
	handler = get_handler(import_type, company)
	frappe.has_permission(handler.doctype, "read", throw=True)
	frappe.response["filename"] = f"{import_type} template.xlsx"
	frappe.response["filecontent"] = build_template(handler)
	frappe.response["type"] = "binary"


@frappe.whitelist()
def get_columns(import_type: str, company: str):
	frappe.has_permission("Excel Import", throw=True)
	handler = get_handler(import_type, company)
	return {
		"submittable": handler.submittable,
		"columns": [
			{"label": _(c.label), "required": c.required, "help": _(c.help) if c.help else ""}
			for c in handler.columns
		],
	}
