# Copyright (c) 2026, ClickNBalance and contributors
# For license information, please see license.txt

import json
import os
import re

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cstr, strip_html

CACHE_KEY = "error_guides"


class ErrorGuide(Document):
	def validate(self):
		if self.match_type == "Regular Expression":
			try:
				re.compile(self.pattern)
			except re.error as e:
				frappe.throw(_("The regular expression is not valid: {0}").format(e))

	def on_update(self):
		frappe.cache.delete_value(CACHE_KEY)

	def on_trash(self):
		frappe.cache.delete_value(CACHE_KEY)


def get_guides():
	"""Enabled guides in the order they are tried. Sent to the desk with the page."""

	def load():
		return frappe.get_all(
			"Error Guide",
			filters={"enabled": 1},
			fields=[
				"name",
				"match_type",
				"pattern",
				"cause",
				"solution",
				"cause_bn",
				"solution_bn",
				"action_label",
				"action_route",
			],
			order_by="priority, name",
		)

	return frappe.cache.get_value(CACHE_KEY, load) or []


def find_guide(message):
	text = " ".join(strip_html(cstr(message)).split())
	for guide in get_guides():
		if guide.match_type == "Regular Expression":
			if re.search(guide.pattern, text, re.IGNORECASE):
				return guide
		elif guide.pattern.strip().lower() in text.lower():
			return guide


def find_solution(message):
	if not (guide := find_guide(message)):
		return ""
	return (guide.solution_bn if frappe.local.lang == "bn" else None) or guide.solution


@frappe.whitelist(methods=["POST"])
def get_help(message: str):
	"""The guide for an error that was just shown, for any signed-in desk user."""
	if frappe.session.user == "Guest":
		return None
	return find_guide(message)


def get_error_text(exception, messages):
	"""What the user would have seen: the errors raised, without notices such as "Item Price added"."""
	errors = [m for m in messages if m.get("raise_exception") or m.get("indicator") == "red"]
	texts = [strip_html(cstr(m.get("message"))) for m in errors or messages]
	return (
		"\n".join(dict.fromkeys(filter(None, texts)))
		or strip_html(cstr(exception))
		or type(exception).__name__
	)


def create_standard_guides():
	"""Add the shipped guides that are missing. Edited ones are left alone."""
	with open(os.path.join(os.path.dirname(__file__), "standard_guides.json"), encoding="utf-8") as f:
		guides = json.load(f)
	for guide in guides:
		if not frappe.db.exists("Error Guide", guide["title"]):
			frappe.get_doc({"doctype": "Error Guide", "is_standard": 1, **guide}).insert(
				ignore_permissions=True
			)
