"""Everyday words that open the right screen from the search bar.

People search for "payslip" or "challan", not for the name of the document. Each entry lists the words
people use for one screen; the search shows that screen when what they typed begins one of the words.
"""

import frappe
from frappe import _

from erpnext.setup.module_switches import is_hidden

# (what it opens, its name, the words, the label when it differs, the filters of the list)
SEARCH_WORDS = (
	# sales
	("DocType", "Customer", ("client", "buyer", "party", "debtor")),
	("DocType", "Quotation", ("quote", "estimate", "price offer")),
	("DocType", "Sales Order", ("so", "customer order", "work order from customer")),
	("DocType", "Delivery Note", ("challan", "delivery challan", "dispatch", "goods out")),
	("DocType", "Sales Invoice", ("sales bill", "bill to customer", "invoice", "cash memo")),
	("DocType", "Sales Invoice", ("credit note", "sales return", "customer return"), "Credit Note", 1),
	("DocType", "Lead", ("prospect", "enquiry", "inquiry")),
	("DocType", "Item Price", ("rate list", "selling price", "price")),
	# purchases
	("DocType", "Supplier", ("vendor", "seller", "creditor")),
	("DocType", "Purchase Order", ("po", "supplier order", "vendor order")),
	("DocType", "Purchase Receipt", ("grn", "goods received", "goods receipt", "goods in", "mrr")),
	("DocType", "Purchase Invoice", ("bill", "purchase bill", "vendor bill", "supplier bill")),
	("DocType", "Purchase Invoice", ("debit note", "purchase return", "vendor return"), "Debit Note", 1),
	("DocType", "Material Request", ("requisition", "indent", "purchase request")),
	# stock
	("DocType", "Item", ("product", "goods", "material")),
	("DocType", "Warehouse", ("godown", "store")),
	("DocType", "Stock Entry", ("stock transfer", "goods issue", "material transfer", "inventory entry")),
	("DocType", "Stock Reconciliation", ("stock count", "stock take", "opening stock", "physical count")),
	("Report", "Stock Balance", ("inventory", "stock on hand", "closing stock")),
	("Report", "Stock Ledger", ("inventory ledger", "bin card", "stock register")),
	# accounts
	("DocType", "Journal Entry", ("voucher", "jv", "journal voucher", "contra")),
	("DocType", "Payment Entry", ("receipt", "money receipt", "payment voucher", "receive payment")),
	("DocType", "Account", ("coa", "gl code", "ledger head", "account head"), "Chart of Accounts"),
	("DocType", "Journal Posting Tool", ("bulk posting", "post vouchers", "bulk post"), "Post Journals"),
	("DocType", "Excel Import", ("upload excel", "import excel", "bulk upload")),
	("Report", "General Ledger", ("cash book", "bank book", "ledger", "gl")),
	("Report", "Day Book", ("daily transactions", "daybook")),
	("Report", "Accounts Receivable", ("customer due", "outstanding", "dues", "ar")),
	("Report", "Accounts Payable", ("supplier due", "vendor due", "ap")),
	("Report", "Profit and Loss Statement", ("income statement", "p&l", "pl", "profit")),
	("Report", "VAT Return Summary", ("mushak 9.1", "vat return")),
	("DocType", "VAT Deduction Certificate", ("mushak 6.6", "vds certificate")),
	# people
	("DocType", "Employee", ("staff", "worker", "personnel")),
	("DocType", "Leave Application", ("holiday request", "day off", "absence")),
	("DocType", "Expense Claim", ("reimbursement", "conveyance", "ta da", "tada")),
	("DocType", "Employee Advance", ("staff loan", "salary advance", "advance to staff")),
	("DocType", "Full and Final Statement", ("final settlement", "f&f", "fnf")),
	# pay
	("DocType", "Salary Slip", ("payslip", "pay slip", "wage slip")),
	("DocType", "Payroll Entry", ("run payroll", "pay salary", "salary process", "wages")),
	("DocType", "Additional Salary", ("bonus", "allowance", "deduction", "arrears")),
	("Report", "Salary Register", ("salary sheet", "pay sheet", "payroll register", "wage sheet")),
	("Report", "Bank Remittance", ("salary bank sheet", "bank advice", "salary transfer")),
	# other sections
	("DocType", "Issue", ("ticket", "complaint", "helpdesk")),
	("DocType", "Asset", ("machinery", "equipment", "fixed asset")),
	("DocType", "Module Settings", ("disable module", "enable module", "hide module", "turn off module")),
	("DocType", "BOM", ("recipe", "bill of materials", "formula")),
)

# above the framework's own results, whose highest is the "Search for" row at 100
EXACT, STARTS = 130, 110


def search(txt: str) -> list[dict]:
	"""Results for the search bar (`awesomebar_search` hook), only for screens the user may open."""
	typed = " ".join(txt.lower().split())
	if len(typed) < 2:
		return []

	results = []
	for kind, name, words, *rest in SEARCH_WORDS:
		word = match(typed, words)
		if not word or not is_allowed(kind, name):
			continue

		label = _(rest[0] if rest else name)
		result = {
			"label": label,
			"value": f"{label} ({word})",
			"description": _("Also called {0}").format(", ".join(words)),
			"route": get_route(kind, name),
			"index": EXACT if word == typed else STARTS,
		}
		if len(rest) > 1:
			result["route_options"] = {"is_return": 1}
		results.append(result)

	return results


def match(typed: str, words: tuple) -> str | None:
	"""The word that was typed, or else one that begins with it. Two letters must be a whole word, since
	they begin too many."""
	if typed in words:
		return typed
	if len(typed) < 3:
		return None
	return next((word for word in words if word.startswith(typed)), None)


def is_allowed(kind: str, name: str) -> bool:
	if is_hidden(kind, name):
		return False
	if kind == "Report":
		report = frappe.db.get_value("Report", name, ["ref_doctype", "disabled"], as_dict=True, cache=True)
		return bool(
			report
			and not report.disabled
			and frappe.has_permission(report.ref_doctype, "report")
			and frappe.get_cached_doc("Report", name).is_permitted()
		)
	return bool(frappe.db.exists("DocType", name, cache=True) and frappe.has_permission(name, "read"))


def get_route(kind: str, name: str) -> list[str]:
	if kind == "Report":
		return ["query-report", name]
	if frappe.get_meta(name).issingle:
		return ["Form", name]
	if name == "Account":
		return ["Tree", name]
	return ["List", name]
