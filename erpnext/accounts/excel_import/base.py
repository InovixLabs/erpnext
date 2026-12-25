# Copyright (c) 2026, ClickNBalance and contributors
# For license information, please see license.txt

"""Excel import that checks everything first and posts all of it or nothing.

A handler describes one kind of import: its columns, a sample, and how rows become documents. The same
columns build the template, so the template can never disagree with the importer.

Checking runs the real save (and submit) inside a transaction that is always rolled back. That finds the
problems posting would find, such as a closed period or a frozen account, without writing anything."""

from dataclasses import dataclass
from io import BytesIO

import frappe
from frappe import _
from frappe.utils import cstr, flt, getdate

from erpnext.accounts.doctype.error_guide.error_guide import find_solution, get_error_text

MAX_ROWS = 5000


@dataclass
class Column:
	label: str
	fieldname: str
	required: bool = False
	help: str = ""
	type: str = "Data"
	options: str | None = None
	width: int = 20


class RowError(Exception):
	def __init__(self, message, row=None, column=None):
		super().__init__(message)
		self.message, self.row, self.column = message, row, column


class ImportHandler:
	label: str
	doctype: str
	#: rows that share this column's value become one document; None makes one document per row
	group_by: str | None = None
	submittable = False
	columns: tuple[Column, ...] = ()
	instructions: tuple[str, ...] = ()

	def __init__(self, company, submit=True):
		self.company = company
		self.submit = submit and self.submittable
		self._links = {}

	# to be implemented by each handler
	def get_sample(self) -> list[dict]:
		raise NotImplementedError

	def make_doc(self, rows: list[frappe._dict]):
		"""Return an unsaved document for the rows of one record. Raise RowError for a bad cell."""
		raise NotImplementedError

	def check_file(self, records) -> list[RowError]:
		"""Checks across records, before any of them is saved."""
		return []

	# -------------------------------------------------------------- running

	def save(self, rows):
		doc = self.make_doc(rows)
		if doc.is_new():
			doc.insert()
		else:
			doc.save()
		if self.submit:
			# _submit skips the background queue some doctypes use for large documents
			getattr(doc, "_submit", doc.submit)()
		return doc.doctype, doc.name

	def run(self, rows, dry_run):
		"""Save every record and return (created, issues, totals). The caller commits or rolls back."""
		records, issues = self.group(rows)
		issues += [self.as_issue(e) for e in self.check_file(records)]
		created = []

		for index, (key, record_rows) in enumerate(records.items()):
			savepoint = f"excel_import_{index}"
			messages = len(frappe.local.message_log)
			frappe.db.savepoint(savepoint)
			cell_errors = self.check_cells(record_rows)
			if cell_errors:
				issues += [self.as_issue(e, key) for e in cell_errors]
				continue
			try:
				created.append(self.save(record_rows))
			except RowError as e:
				frappe.db.rollback(save_point=savepoint)
				issues.append(self.as_issue(e, key, record_rows))
			except Exception as e:
				frappe.db.rollback(save_point=savepoint)
				text = get_error_text(e, frappe.local.message_log[messages:])
				if not isinstance(
					e, frappe.ValidationError | frappe.PermissionError | frappe.DoesNotExistError
				):
					frappe.log_error(title=f"Excel Import: {self.label}")
				issues.append(self.as_issue(RowError(text), key, record_rows))
			finally:
				del frappe.local.message_log[messages:]

		return created, issues, len(records)

	def group(self, rows):
		records, issues = {}, []
		if not self.group_by:
			return {str(row._row): [row] for row in rows}, issues

		label = next(c.label for c in self.columns if c.fieldname == self.group_by)
		for row in rows:
			key = cstr(row.get(self.group_by)).strip()
			if not key:
				issues.append(self.as_issue(RowError(_("{0} is empty.").format(_(label)), row._row, label)))
				continue
			records.setdefault(key, []).append(row)
		return records, issues

	def as_issue(self, error, record=None, rows=None):
		row = error.row
		if row is None and rows:
			first, last = rows[0]._row, rows[-1]._row
			row = str(first) if first == last else f"{first}-{last}"
		return {
			"row_no": cstr(row),
			"record": record if self.group_by else "",
			"column_name": _(error.column) if error.column else "",
			"problem": error.message,
			"solution": find_solution(error.message),
		}

	# -------------------------------------------------------------- cells

	def check_cells(self, rows):
		"""Convert the cells in place and return every bad one, so all can be fixed in one go."""
		errors = []
		for row in rows:
			for column in self.columns:
				try:
					row[column.fieldname] = self.convert(row.get(column.fieldname), column, row)
				except RowError as e:
					e.row, e.column = row._row, column.label
					errors.append(e)
		return errors

	def convert(self, value, column, row):
		if isinstance(value, str):
			value = value.strip()
		if value in (None, ""):
			if column.required:
				raise RowError(_("{0} is empty.").format(_(column.label)))
			return None

		if column.type == "Date":
			return self.to_date(value)
		if column.type in ("Currency", "Float", "Percent"):
			return self.to_number(value)
		if column.type == "Select":
			options = column.options.split("\n")
			match = next((o for o in options if o.lower() == cstr(value).lower()), None)
			if match is None:
				raise RowError(_("{0} is not allowed. Use one of: {1}.").format(value, ", ".join(options)))
			return match
		if column.type == "Account":
			return self.find_account(value)
		if column.type == "Link":
			return self.find_link(column.options, value)
		return clean_text(value)

	def to_date(self, value):
		if hasattr(value, "year"):
			return getdate(value)
		text = cstr(value)
		from datetime import datetime

		for pattern in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y", "%d-%b-%Y", "%d %b %Y"):
			try:
				return datetime.strptime(text, pattern).date()
			except ValueError:
				continue
		raise RowError(_("{0} is not a date. Write it as DD-MM-YYYY, for example 31-12-2026.").format(text))

	def to_number(self, value):
		if isinstance(value, int | float):
			return flt(value)
		text = cstr(value).replace(",", "").replace("৳", "").strip()
		try:
			return float(text)
		except ValueError:
			raise RowError(_("{0} is not a number.").format(value)) from None

	def find_account(self, value):
		"""Accept the code, the name, or the full account name."""
		text = clean_text(value)
		if ("Account", text) in self._links:
			return self._links["Account", text]

		found = frappe.db.get_value(
			"Account", {"name": text, "company": self.company}, ["name", "is_group", "disabled"], as_dict=True
		)
		for field in ("account_number", "account_name"):
			if found:
				break
			matches = frappe.get_all(
				"Account", {field: text, "company": self.company}, ["name", "is_group", "disabled"], limit=3
			)
			if len(matches) > 1:
				raise RowError(_("{0} matches more than one account. Use the account code.").format(text))
			found = matches[0] if matches else None

		if not found:
			raise RowError(_("Account {0} was not found in {1}.").format(text, self.company))
		if found.is_group:
			raise RowError(_("{0} is a group. Choose an account under it.").format(found.name))
		if found.disabled:
			raise RowError(_("Account {0} is disabled.").format(found.name))
		self._links["Account", text] = found.name
		return found.name

	def find_link(self, doctype, value):
		text = clean_text(value)
		if (doctype, text) in self._links:
			return self._links[doctype, text]

		name = frappe.db.exists(doctype, text)
		meta = frappe.get_meta(doctype)
		if not name and meta.title_field and meta.title_field != "name":
			filters = {meta.title_field: text}
			if meta.has_field("company"):
				filters["company"] = self.company
			matches = frappe.get_all(doctype, filters, pluck="name", limit=2)
			if len(matches) > 1:
				raise RowError(
					_("{0} {1} matches more than one record. Use its ID.").format(_(doctype), text)
				)
			name = matches[0] if matches else None
		if not name and doctype == "Cost Center":
			name = frappe.db.get_value(doctype, {"cost_center_name": text, "company": self.company})
		if not name and doctype == "Warehouse":
			name = frappe.db.get_value(doctype, {"warehouse_name": text, "company": self.company})
		if not name:
			raise RowError(_("{0} {1} does not exist.").format(_(doctype), text))
		self._links[doctype, text] = name
		return name


def clean_text(value):
	"""Excel turns codes such as 1310 into 1310.0"""
	if isinstance(value, float) and value.is_integer():
		value = int(value)
	return cstr(value).strip()


# ------------------------------------------------------------------ files


def read_file(content, handler):
	"""Return the rows of the first sheet as dicts keyed by fieldname, with the Excel row number in _row."""
	from openpyxl import load_workbook

	try:
		workbook = load_workbook(BytesIO(content), read_only=True, data_only=True)
	except Exception:
		frappe.throw(
			_("This file could not be read. Save it as an Excel workbook (.xlsx) and attach it again.")
		)

	sheet = workbook["Data"] if "Data" in workbook.sheetnames else workbook.worksheets[0]
	by_label = {}
	for column in handler.columns:
		for label in (column.label, _(column.label)):
			by_label[normalise(label)] = column.fieldname
			# templates downloaded before "Vendor" became "Supplier"
			by_label.setdefault(normalise(label).replace("supplier", "vendor"), column.fieldname)

	header, rows, unknown = None, [], []
	for number, values in enumerate(sheet.iter_rows(values_only=True), 1):
		if not any(v not in (None, "") for v in values):
			continue
		if header is None:
			header = [by_label.get(normalise(v)) for v in values]
			unknown = [cstr(v) for v, f in zip(values, header, strict=True) if v and not f]
			continue
		row = frappe._dict(_row=number)
		for fieldname, value in zip(header, values, strict=False):
			if fieldname:
				row[fieldname] = value
		if len(row) > 1 and any(v not in (None, "") for k, v in row.items() if k != "_row"):
			rows.append(row)
		if len(rows) > MAX_ROWS:
			frappe.throw(_("The file has more than {0} rows. Split it into smaller files.").format(MAX_ROWS))

	if header is None:
		frappe.throw(_("The file is empty."))
	missing = [c.label for c in handler.columns if c.required and c.fieldname not in header]
	if missing:
		frappe.throw(
			_("These columns are missing: {0}. Download the template and use its column names.").format(
				frappe.bold(", ".join(_(m) for m in missing))
			),
			title=_("Wrong Template"),
		)
	return rows, unknown


def normalise(label):
	return cstr(label).replace("*", "").strip().lower()


def build_template(handler):
	"""An Excel file with sample rows, an instruction sheet and drop-downs."""
	from openpyxl import Workbook
	from openpyxl.styles import Alignment, Font, PatternFill
	from openpyxl.utils import get_column_letter
	from openpyxl.worksheet.datavalidation import DataValidation

	workbook = Workbook()
	sheet = workbook.active
	sheet.title = "Data"
	required_fill = PatternFill("solid", fgColor="1F4E78")
	optional_fill = PatternFill("solid", fgColor="7F8C9A")

	for index, column in enumerate(handler.columns, 1):
		cell = sheet.cell(1, index, _(column.label) + (" *" if column.required else ""))
		cell.font = Font(bold=True, color="FFFFFF")
		cell.fill = required_fill if column.required else optional_fill
		cell.alignment = Alignment(wrap_text=True, vertical="center")
		letter = get_column_letter(index)
		sheet.column_dimensions[letter].width = column.width
		if column.type == "Select":
			validation = DataValidation(
				type="list", formula1='"{}"'.format(",".join(column.options.split("\n"))), allow_blank=True
			)
			sheet.add_data_validation(validation)
			validation.add(f"{letter}2:{letter}{MAX_ROWS}")

	for number, sample in enumerate(handler.get_sample(), 2):
		for index, column in enumerate(handler.columns, 1):
			cell = sheet.cell(number, index, sample.get(column.fieldname))
			if column.type == "Date":
				cell.number_format = "DD-MM-YYYY"
			elif column.type == "Currency":
				cell.number_format = "#,##0.00"
	sheet.freeze_panes = "A2"

	guide = workbook.create_sheet("Instructions")
	guide.column_dimensions["A"].width = 26
	guide.column_dimensions["B"].width = 12
	guide.column_dimensions["C"].width = 90
	guide.append([_("How to fill in: {0}").format(_(handler.label))])
	guide["A1"].font = Font(bold=True, size=14)
	steps = [
		_("Replace the sample rows in the Data sheet with your own. Keep the first row as it is."),
		_("Columns marked with * are required."),
		*[_(line) for line in handler.instructions],
		_("Attach the file in Excel Import and press Check File. Nothing is saved until you press Post."),
	]
	for number, step in enumerate(steps, 1):
		guide.append([f"{number}. {step}"])
	guide.append([])
	guide.append([_("Column"), _("Required"), _("What to write")])
	for cell in guide[guide.max_row]:
		cell.font = Font(bold=True)
	for column in handler.columns:
		text = _(column.help) if column.help else ""
		if column.type == "Select":
			text = (text + " " if text else "") + _("One of: {0}").format(
				", ".join(column.options.split("\n"))
			)
		elif column.type == "Date":
			text = (text + " " if text else "") + _("Date as DD-MM-YYYY")
		guide.append([_(column.label), _("Yes") if column.required else _("No"), text])
		guide.cell(guide.max_row, 3).alignment = Alignment(wrap_text=True)

	output = BytesIO()
	workbook.save(output)
	return output.getvalue()
