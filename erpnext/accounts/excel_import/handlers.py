# Copyright (c) 2026, ClickNBalance and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import cstr, flt, getdate, nowdate

from erpnext.accounts.excel_import.base import Column, ImportHandler, RowError, clean_text


def first(doctype, filters, field="name", fallback=None):
	return frappe.db.get_value(doctype, filters, field, order_by="creation asc") or fallback


class JournalEntries(ImportHandler):
	label = "Journal Entries"
	doctype = "Journal Entry"
	group_by = "voucher_no"
	submittable = True
	columns = (
		Column(
			"Voucher No",
			"voucher_no",
			True,
			"Your own number. Rows with the same number become one journal.",
			width=14,
		),
		Column("Date", "posting_date", True, type="Date", width=14),
		Column(
			"Account",
			"account",
			True,
			"Account code, for example 6210, or the account name.",
			"Account",
			width=32,
		),
		Column("Debit", "debit", type="Currency", width=16),
		Column("Credit", "credit", type="Currency", width=16),
		Column(
			"Party Type",
			"party_type",
			help="Needed for receivable and payable accounts.",
			type="Select",
			options="Customer\nSupplier\nEmployee",
			width=14,
		),
		Column("Party", "party", help="Customer, supplier or employee name or ID.", width=28),
		Column("Cost Center", "cost_center", type="Link", options="Cost Center", width=20),
		Column("Note", "remark", width=36),
		Column("Reference No", "reference_no", help="Cheque or bill number.", width=18),
		Column(
			"Reference Date",
			"reference_date",
			help="Needed when there is a Reference No.",
			type="Date",
			width=16,
		),
	)
	instructions = (
		"Total debit and total credit must be equal for each Voucher No.",
		"Fill in either Debit or Credit on a row, never both.",
	)

	def get_sample(self):
		accounts = self.sample_accounts()
		today = getdate(nowdate())
		return [
			dict(
				voucher_no="JV-1", posting_date=today, account=accounts[0], debit=25000, remark="Office rent"
			),
			dict(
				voucher_no="JV-1", posting_date=today, account=accounts[1], credit=25000, remark="Office rent"
			),
			dict(
				voucher_no="JV-2",
				posting_date=today,
				account=accounts[2],
				debit=1200,
				remark="Paper and pens",
			),
			dict(
				voucher_no="JV-2",
				posting_date=today,
				account=accounts[1],
				credit=1200,
				remark="Paper and pens",
			),
		]

	def sample_accounts(self):
		def pick(filters, *names):
			for name in names:
				if row := frappe.db.get_value(
					"Account",
					{"company": self.company, "is_group": 0, "account_name": name},
					["account_number", "account_name"],
				):
					return row[0] or row[1]
			row = frappe.db.get_value(
				"Account",
				{"company": self.company, "is_group": 0, **filters},
				["account_number", "account_name"],
			)
			return (row[0] or row[1]) if row else names[0]

		return (
			pick({"root_type": "Expense", "account_type": ""}, "Office Rent"),
			pick({"account_type": "Cash"}, "Cash"),
			pick({"root_type": "Expense", "account_type": ""}, "Print and Stationery"),
		)

	def check_file(self, records):
		errors = []
		self.total_debit = self.total_credit = 0
		for rows in records.values():
			debit = credit = 0
			for row in rows:
				try:
					debit += self.to_number(row.get("debit") or 0)
					credit += self.to_number(row.get("credit") or 0)
				except RowError:
					break  # check_cells reports the cell itself
			self.total_debit += debit
			self.total_credit += credit
		return errors

	def make_doc(self, rows):
		dates = {row.posting_date for row in rows}
		if len(dates) > 1:
			raise RowError(_("The rows of one voucher have different dates."), column="Date")

		debit, credit = sum(flt(r.debit) for r in rows), sum(flt(r.credit) for r in rows)
		if flt(debit - credit, 2):
			raise RowError(
				_("Total Debit must be equal to Total Credit. The difference is {0}").format(
					frappe.format(debit - credit, "Currency")
				)
			)

		head = rows[0]
		doc = frappe.new_doc("Journal Entry")
		doc.update(
			{
				"company": self.company,
				"posting_date": head.posting_date,
				"voucher_type": "Journal Entry",
				"cheque_no": next((r.reference_no for r in rows if r.reference_no), None),
				"cheque_date": next((r.reference_date for r in rows if r.reference_date), None),
				"user_remark": next((r.remark for r in rows if r.remark), None),
			}
		)
		for row in rows:
			if row.debit and row.credit:
				raise RowError(_("Fill in Debit or Credit, not both."), row._row, "Debit")
			if not (row.debit or row.credit):
				raise RowError(_("Both Debit and Credit are empty."), row._row, "Debit")
			if flt(row.debit) < 0 or flt(row.credit) < 0:
				raise RowError(
					_("Amounts cannot be negative. Use the other column instead."), row._row, "Debit"
				)

			account = frappe.get_cached_value(
				"Account", row.account, ["account_type", "report_type"], as_dict=True
			)
			if account.account_type in ("Receivable", "Payable") and not (row.party_type and row.party):
				raise RowError(
					_("Party Type and Party are needed for the {0} account {1}.").format(
						_(account.account_type), row.account
					),
					row._row,
					"Party",
				)
			doc.append(
				"accounts",
				{
					"account": row.account,
					"party_type": row.party_type,
					"party": self.find_party(row) if row.party else None,
					"debit_in_account_currency": flt(row.debit),
					"credit_in_account_currency": flt(row.credit),
					"cost_center": row.cost_center
					or frappe.get_cached_value("Company", self.company, "cost_center"),
					"user_remark": row.remark,
				},
			)
		return doc

	def find_party(self, row):
		if not row.party_type:
			raise RowError(_("Choose the Party Type."), row._row, "Party Type")
		try:
			return self.find_link(row.party_type, row.party)
		except RowError as e:
			raise RowError(e.message, row._row, "Party") from None


class OpeningBalances(JournalEntries):
	label = "Opening Balances"
	group_by = None
	columns = tuple(
		c
		for c in JournalEntries.columns
		if c.fieldname in ("posting_date", "account", "debit", "credit", "party_type", "party", "remark")
	)
	instructions = (
		"Write one row for each account. For customers and suppliers, write one row for each party.",
		"The whole file becomes one opening journal. Any difference goes to Temporary Opening, so check it afterwards.",
		"Use the date before your first day of work in the system.",
	)

	def group(self, rows):
		return ({_("Opening"): rows} if rows else {}), []

	def get_sample(self):
		cash = self.sample_accounts()[1]
		equity = first(
			"Account",
			{"company": self.company, "is_group": 0, "account_name": "Capital Stock"},
			"account_name",
			"Capital Stock",
		)
		today = getdate(nowdate())
		return [
			dict(posting_date=today, account=cash, debit=500000, remark="Opening cash"),
			dict(posting_date=today, account=equity, credit=500000, remark="Opening capital"),
		]

	def make_doc(self, rows):
		difference = flt(sum(flt(r.debit) - flt(r.credit) for r in rows), 2)
		if difference:
			temporary = frappe.db.get_value(
				"Account", {"company": self.company, "account_type": "Temporary", "is_group": 0}
			)
			if not temporary:
				raise RowError(
					_("Debit and credit differ by {0}, and there is no Temporary Opening account.").format(
						difference
					)
				)
			rows = [
				*rows,
				frappe._dict(
					_row=rows[-1]._row,
					posting_date=rows[0].posting_date,
					account=temporary,
					debit=max(-difference, 0),
					credit=max(difference, 0),
				),
			]
		doc = super().make_doc(rows)
		doc.is_opening = "Yes"
		doc.voucher_type = "Opening Entry"
		return doc


class PartyHandler(ImportHandler):
	"""Suppliers and customers: create new ones, or update those that match by ID, BIN, TIN or name."""

	name_field: str
	address_columns = (
		Column("Address Line 1", "address_line1", width=34),
		Column("Address Line 2", "address_line2", width=24),
		Column("City or District", "city", help="Needed when an address is given.", width=18),
		Column("Post Code", "pincode", width=12),
		Column(
			"Country",
			"country",
			help="Empty means the company's country.",
			type="Link",
			options="Country",
			width=16,
		),
		Column("Mobile", "mobile", width=18),
		Column("Email", "email", width=26),
	)
	instructions = (
		"To update an existing record, write its ID, or the same BIN, TIN or name. Empty cells leave the old value as it is.",
		"Write BIN, TIN and phone numbers as text, so that Excel keeps leading zeros.",
	)

	def check_file(self, records):
		errors, seen = [], {}
		for rows in records.values():
			for field, label in (("bin_no", "BIN"), ("record_id", "ID")):
				value = clean_text(rows[0].get(field))
				if not value:
					continue
				if (field, value) in seen:
					errors.append(
						RowError(
							_("{0} {1} is also in row {2}.").format(label, value, seen[field, value]),
							rows[0]._row,
							label,
						)
					)
				seen[field, value] = rows[0]._row
		return errors

	def find_existing(self, row):
		if row.record_id:
			if not frappe.db.exists(self.doctype, row.record_id):
				raise RowError(
					_("{0} {1} does not exist.").format(_(self.doctype), row.record_id), row._row, "ID"
				)
			return row.record_id

		has_bin = frappe.get_meta(self.doctype).has_field("bin_no")
		for field in ("bin_no", "tax_id", "party_name"):
			if not row.get(field) or (field == "bin_no" and not has_bin):
				continue
			column = self.name_field if field == "party_name" else field
			matches = frappe.get_all(self.doctype, {column: row[field]}, pluck="name", limit=2)
			if len(matches) > 1:
				raise RowError(
					_("{0} matches more than one record. Write the ID.").format(row[field]), row._row
				)
			if matches:
				return matches[0]

	def save(self, rows):
		doctype, name = super().save(rows)
		self.save_address(rows[0], name)
		self.save_contact(rows[0], name)
		return doctype, name

	def make_doc(self, rows):
		row = rows[0]
		existing = self.find_existing(row)
		doc = frappe.get_doc(self.doctype, existing) if existing else frappe.new_doc(self.doctype)
		values = self.get_values(row)
		if existing:
			values = {k: v for k, v in values.items() if v not in (None, "")}
		doc.update(values)
		return doc

	def save_address(self, row, name):
		if not row.address_line1:
			return
		if not row.city:
			raise RowError(_("City or District is empty."), row._row, "City or District")
		existing = frappe.db.get_value(
			"Dynamic Link",
			{"link_doctype": self.doctype, "link_name": name, "parenttype": "Address"},
			"parent",
			order_by="creation asc",
		)
		address = frappe.get_doc("Address", existing) if existing else frappe.new_doc("Address")
		address.update(
			{
				"address_line1": row.address_line1,
				"address_line2": row.address_line2 or address.address_line2,
				"city": row.city,
				"pincode": row.pincode or address.pincode,
				"country": row.country
				or address.country
				or frappe.get_cached_value("Company", self.company, "country"),
			}
		)
		if not existing:
			address.update(
				{"address_title": row.party_name, "address_type": "Billing", "is_primary_address": 1}
			)
			address.append("links", {"link_doctype": self.doctype, "link_name": name})
		address.save()

	def save_contact(self, row, name):
		if not (row.mobile or row.email):
			return
		existing = frappe.db.get_value(
			"Dynamic Link",
			{"link_doctype": self.doctype, "link_name": name, "parenttype": "Contact"},
			"parent",
			order_by="creation asc",
		)
		contact = frappe.get_doc("Contact", existing) if existing else frappe.new_doc("Contact")
		if not existing:
			contact.first_name = row.party_name
			contact.is_primary_contact = 1
			contact.append("links", {"link_doctype": self.doctype, "link_name": name})
		if row.email and row.email not in [d.email_id for d in contact.email_ids]:
			contact.append("email_ids", {"email_id": row.email, "is_primary": 0 if contact.email_ids else 1})
		if row.mobile and row.mobile not in [d.phone for d in contact.phone_nos]:
			contact.append(
				"phone_nos",
				{
					"phone": row.mobile,
					"is_primary_mobile_no": 0
					if any(d.is_primary_mobile_no for d in contact.phone_nos)
					else 1,
				},
			)
		contact.save()


class Suppliers(PartyHandler):
	label = "Suppliers"
	doctype = "Supplier"
	name_field = "supplier_name"
	columns = (
		Column("ID", "record_id", help="Only to update a supplier that already exists.", width=16),
		Column("Supplier Name", "party_name", True, width=32),
		Column("Supplier Group", "party_group", type="Link", options="Supplier Group", width=18),
		Column(
			"Supplier Type", "party_type", type="Select", options="Company\nIndividual\nPartnership", width=14
		),
		Column("TIN", "tax_id", help="12 digits.", width=18),
		Column("BIN", "bin_no", help="13 digits.", width=18),
		Column(
			"Tax Status",
			"vat_status",
			help="For example VAT Registered, Turnover Tax or Unregistered.",
			type="Link",
			options="VAT Registration Status",
			width=18,
		),
		Column("PSR Available", "psr_available", type="Select", options="Yes\nNo", width=14),
		Column("PSR Tax Year", "psr_tax_year", help="For example 2026-27.", width=14),
		Column("PSR Valid Till", "psr_valid_till", type="Date", width=16),
		Column("TDS Category", "tds_category", type="Link", options="Tax Withholding Category", width=28),
		Column("VDS Service", "vds_service", type="Link", options="VDS Service", width=24),
		*PartyHandler.address_columns,
	)

	def __init__(self, company, submit=True):
		super().__init__(company, submit)
		if not frappe.get_meta("Supplier").has_field("bin_no"):
			hidden = {
				"bin_no",
				"vat_status",
				"psr_available",
				"psr_tax_year",
				"psr_valid_till",
				"vds_service",
			}
			self.columns = [c for c in self.columns if c.fieldname not in hidden]

	def get_sample(self):
		group = first("Supplier Group", {"is_group": 0}, fallback="Local")
		return [
			dict(
				party_name="Padma Packaging Ltd",
				party_group=group,
				party_type="Company",
				tax_id="123456789012",
				bin_no="0012345670101",
				vat_status="VAT Registered",
				psr_available="Yes",
				psr_tax_year="2026-27",
				address_line1="12 Tejgaon Industrial Area",
				city="Dhaka",
				pincode="1208",
				mobile="01700000001",
				email="accounts@padma.example",
			),
			dict(
				party_name="Karim Transport",
				party_group=group,
				party_type="Individual",
				tax_id="123456789013",
				vat_status="Unregistered",
				psr_available="No",
				address_line1="Station Road",
				city="Chattogram",
				mobile="01800000002",
			),
		]

	def get_values(self, row):
		values = {
			"supplier_name": row.party_name,
			"supplier_group": row.party_group,
			"supplier_type": row.party_type,
			"tax_id": row.tax_id,
			"tax_withholding_category": row.tds_category,
		}
		for field in (
			"bin_no",
			"vat_status",
			"psr_available",
			"psr_tax_year",
			"psr_valid_till",
			"vds_service",
		):
			values[field] = row.get(field)
		if not row.record_id and not self.find_existing(row):
			values["supplier_type"] = row.party_type or "Company"
			values["supplier_group"] = row.party_group or frappe.db.get_single_value(
				"Buying Settings", "supplier_group"
			)
			values["psr_available"] = row.psr_available or "No"
		return values


class Customers(PartyHandler):
	label = "Customers"
	doctype = "Customer"
	name_field = "customer_name"
	columns = (
		Column("ID", "record_id", help="Only to update a customer that already exists.", width=16),
		Column("Customer Name", "party_name", True, width=32),
		Column("Customer Group", "party_group", type="Link", options="Customer Group", width=18),
		Column("Territory", "territory", type="Link", options="Territory", width=16),
		Column(
			"Customer Type", "party_type", type="Select", options="Company\nIndividual\nPartnership", width=14
		),
		Column("TIN", "tax_id", help="12 digits.", width=18),
		Column("BIN", "bin_no", help="13 digits.", width=18),
		Column("Tax Status", "vat_status", type="Link", options="VAT Registration Status", width=18),
		*PartyHandler.address_columns,
	)

	def __init__(self, company, submit=True):
		super().__init__(company, submit)
		if not frappe.get_meta("Customer").has_field("bin_no"):
			self.columns = [c for c in self.columns if c.fieldname not in ("bin_no", "vat_status")]

	def get_sample(self):
		return [
			dict(
				party_name="Meghna Retail Ltd",
				party_type="Company",
				tax_id="223456789012",
				bin_no="0022345670101",
				vat_status="VAT Registered",
				address_line1="45 Gulshan Avenue",
				city="Dhaka",
				pincode="1212",
				mobile="01700000011",
				email="buy@meghna.example",
			),
			dict(
				party_name="Rahima Store",
				party_type="Individual",
				vat_status="Unregistered",
				address_line1="College Road",
				city="Sylhet",
				mobile="01900000012",
			),
		]

	def get_values(self, row):
		values = {
			"customer_name": row.party_name,
			"customer_group": row.party_group,
			"territory": row.territory,
			"customer_type": row.party_type,
			"tax_id": row.tax_id,
			"bin_no": row.get("bin_no"),
			"vat_status": row.get("vat_status"),
		}
		if not row.record_id and not self.find_existing(row):
			values["customer_type"] = row.party_type or "Company"
		return values


class Items(ImportHandler):
	label = "Items"
	doctype = "Item"
	columns = (
		Column("Item Code", "item_code", True, "An existing code updates that item.", width=18),
		Column("Item Name", "item_name", True, width=32),
		Column("Item Group", "item_group", True, type="Link", options="Item Group", width=20),
		Column("Unit", "stock_uom", True, "For example Nos, Kg or Box.", "Link", "UOM", 12),
		Column("Kept in Stock", "is_stock_item", type="Select", options="Yes\nNo", width=14),
		Column("Selling Price", "standard_rate", type="Currency", width=16),
		Column("HS Code", "customs_tariff_number", type="Link", options="Customs Tariff Number", width=16),
		Column("VDS Service", "vds_service", type="Link", options="VDS Service", width=24),
		Column("Description", "description", width=40),
	)
	instructions = ("The unit and Kept in Stock cannot be changed after an item has been used.",)

	def __init__(self, company, submit=True):
		super().__init__(company, submit)
		if not frappe.get_meta("Item").has_field("vds_service"):
			self.columns = [c for c in self.columns if c.fieldname != "vds_service"]

	def get_sample(self):
		group = first("Item Group", {"is_group": 0}, fallback="Products")
		return [
			dict(
				item_code="CTN-001",
				item_name="Carton box, 12 x 10",
				item_group=group,
				stock_uom="Nos",
				is_stock_item="Yes",
				standard_rate=45,
			),
			dict(
				item_code="SRV-001",
				item_name="Delivery service",
				item_group=group,
				stock_uom="Nos",
				is_stock_item="No",
				standard_rate=500,
			),
		]

	def make_doc(self, rows):
		row = rows[0]
		exists = frappe.db.exists("Item", row.item_code)
		doc = frappe.get_doc("Item", exists) if exists else frappe.new_doc("Item")
		values = {
			c.fieldname: row.get(c.fieldname) for c in self.columns if row.get(c.fieldname) not in (None, "")
		}
		if "is_stock_item" in values or not exists:
			values["is_stock_item"] = 0 if row.is_stock_item == "No" else 1
		if exists:
			values.pop("standard_rate", None)  # only sets the first price of a new item
		doc.update(values)
		return doc


class ChartOfAccounts(ImportHandler):
	label = "Chart of Accounts"
	doctype = "Account"
	columns = (
		Column("Account Code", "account_number", width=16),
		Column("Account Name", "account_name", True, width=34),
		Column(
			"Parent Account",
			"parent_account",
			True,
			"Code or name of the group it belongs to. The group can be earlier in this file.",
			width=34,
		),
		Column("Is Group", "is_group", type="Select", options="Yes\nNo", width=12),
		Column(
			"Account Type",
			"account_type",
			help="Only when needed, for example Bank, Cash, Tax, Receivable or Payable.",
			width=20,
		),
	)
	instructions = (
		"This adds new accounts to the chart. To give codes to existing accounts, use the Account Codes template.",
		"Write a group above the accounts that go under it.",
	)

	def get_sample(self):
		def ref(name, root):
			row = frappe.db.get_value(
				"Account",
				{"company": self.company, "is_group": 1, "account_name": name},
				["account_number", "account_name"],
			) or frappe.db.get_value(
				"Account",
				{"company": self.company, "is_group": 1, "root_type": root},
				["account_number", "account_name"],
				order_by="lft desc",
			)
			return (row[0] or row[1]) if row else name

		return [
			dict(
				account_number="6280",
				account_name="Vehicle Running Costs",
				parent_account=ref("Office Expenses", "Expense"),
				is_group="No",
			),
			dict(
				account_number="1125",
				account_name="City Bank - Current",
				parent_account=ref("Bank Accounts", "Asset"),
				is_group="No",
				account_type="Bank",
			),
		]

	def make_doc(self, rows):
		row = rows[0]
		parent = clean_text(row.parent_account)
		match = frappe.db.get_value("Account", {"name": parent, "company": self.company, "is_group": 1})
		for field in ("account_number", "account_name"):
			match = match or frappe.db.get_value(
				"Account", {field: parent, "company": self.company, "is_group": 1}
			)
		if not match:
			raise RowError(
				_("Group account {0} was not found in {1}.").format(parent, self.company),
				row._row,
				"Parent Account",
			)

		allowed = frappe.get_meta("Account").get_field("account_type").options.split("\n")
		if row.account_type and row.account_type not in allowed:
			raise RowError(
				_("{0} is not an account type. Use one of: {1}.").format(
					row.account_type, ", ".join(filter(None, allowed))
				),
				row._row,
				"Account Type",
			)
		return frappe.get_doc(
			{
				"doctype": "Account",
				"company": self.company,
				"account_number": row.account_number,
				"account_name": row.account_name,
				"parent_account": match,
				"is_group": 1 if row.is_group == "Yes" else 0,
				"account_type": row.account_type,
			}
		)


class AccountCodes(ImportHandler):
	"""Give codes to accounts of a company that is already in use. Balances are not touched."""

	label = "Account Codes"
	doctype = "Account"
	columns = (
		Column("Current Account", "account", True, "Do not change this column.", width=44),
		Column("New Code", "account_number", True, width=14),
		Column("New Name", "account_name", help="Leave empty to keep the name.", width=34),
	)
	instructions = (
		"The template lists the accounts of your company. Write a code beside each one that should change.",
		"Delete the rows you do not want to change.",
		"Post it when nobody is entering transactions. The system refuses for a few minutes after the last entry.",
	)

	def get_sample(self):
		accounts = frappe.get_all(
			"Account",
			{"company": self.company},
			["name", "account_number", "account_name"],
			order_by="lft",
			limit=0,
		)
		return [dict(account=a.name, account_number=a.account_number) for a in accounts]

	def run(self, rows, dry_run):
		self.dry_run = dry_run
		return super().run([r for r in rows if r.get("account_number") not in (None, "")], dry_run)

	def check_file(self, records):
		errors, seen = [], {}
		for rows in records.values():
			code = clean_text(rows[0].account_number)
			if code in seen:
				errors.append(
					RowError(
						_("Code {0} is also in row {1}.").format(code, seen[code]), rows[0]._row, "New Code"
					)
				)
			seen[code] = rows[0]._row
		self.leaving = {clean_text(r[0].account): clean_text(r[0].account_number) for r in records.values()}
		return errors

	def save(self, rows):
		from erpnext.accounts.doctype.account.account import update_account_number

		row = rows[0]
		account = frappe.db.get_value(
			"Account",
			{"name": row.account, "company": self.company},
			["name", "account_number", "account_name"],
			as_dict=True,
		)
		if not account:
			raise RowError(
				_("Account {0} was not found in {1}.").format(row.account, self.company),
				row._row,
				"Current Account",
			)

		code, name = clean_text(row.account_number), row.account_name or account.account_name
		if cstr(account.account_number) == code and name == account.account_name:
			return "Account", account.name

		holder = frappe.db.get_value(
			"Account", {"account_number": code, "company": self.company, "name": ("!=", account.name)}
		)
		if holder:
			raise RowError(_("Code {0} is already used by {1}.").format(code, holder), row._row, "New Code")

		frappe.get_cached_doc("Account", account.name).check_permission("write")
		if self.dry_run:
			# renaming touches every ledger table, so the check stops here
			return "Account", account.name
		return "Account", update_account_number(account.name, name, code) or account.name


class InvoiceHandler(ImportHandler):
	group_by = "invoice_no"
	submittable = True
	party_field: str
	template_doctype: str
	instructions = (
		"Rows with the same invoice number become one invoice with several lines.",
		"Amounts are in your company's currency.",
		"Write the name of a tax template to add VAT. Leave it empty for no VAT.",
	)

	def make_doc(self, rows):
		head = rows[0]
		for field, label in (
			(self.party_field, "party"),
			("posting_date", "date"),
			("tax_template", "tax template"),
		):
			if len({r.get(field) for r in rows if r.get(field)}) > 1:
				raise RowError(_("The rows of one invoice have a different {0}.").format(_(label)))

		doc = frappe.new_doc(self.doctype)
		doc.update(
			{
				"company": self.company,
				self.party_field: head[self.party_field],
				"posting_date": head.posting_date,
				"set_posting_time": 1,
				"currency": frappe.get_cached_value("Company", self.company, "default_currency"),
				"conversion_rate": 1,
				"due_date": head.due_date or head.posting_date,
				**self.get_head(head),
			}
		)
		for row in rows:
			doc.append(
				"items",
				{
					"item_code": row.item_code,
					"qty": row.qty,
					"rate": row.rate,
					"cost_center": row.cost_center,
				},
			)
		doc.set_missing_values()
		# keep the prices of the file, not those of a price list
		for line, row in zip(doc.items, rows, strict=True):
			line.update(
				{"rate": row.rate, "price_list_rate": row.rate, "discount_percentage": 0, "margin_type": None}
			)
		doc.ignore_pricing_rule = 1

		template = next((r.tax_template for r in rows if r.tax_template), None)
		doc.taxes_and_charges = template
		doc.set("taxes", [])
		if template:
			from erpnext.controllers.accounts_controller import get_taxes_and_charges

			doc.extend("taxes", get_taxes_and_charges(self.template_doctype, template))
		return doc

	def sample_item(self, **filters):
		return first(
			"Item", {"disabled": 0, "has_variants": 0, "is_fixed_asset": 0, **filters}, fallback="SRV-001"
		)

	def sample_template(self):
		return frappe.db.get_value(
			self.template_doctype, {"company": self.company, "is_default": 1, "disabled": 0}, "title"
		)


class PurchaseInvoices(InvoiceHandler):
	label = "Purchase Invoices"
	doctype = "Purchase Invoice"
	party_field = "supplier"
	template_doctype = "Purchase Taxes and Charges Template"
	columns = (
		Column("Supplier Bill No", "invoice_no", True, width=18),
		Column("Supplier", "supplier", True, type="Link", options="Supplier", width=30),
		Column("Posting Date", "posting_date", True, type="Date", width=14),
		Column("Bill Date", "bill_date", type="Date", width=14),
		Column("Due Date", "due_date", type="Date", width=14),
		Column("Mushak 6.3 No", "mushak_63_no", width=18),
		Column("Item Code", "item_code", True, type="Link", options="Item", width=20),
		Column("Quantity", "qty", True, type="Float", width=12),
		Column("Rate", "rate", True, type="Currency", width=14),
		Column(
			"Tax Template",
			"tax_template",
			type="Link",
			options="Purchase Taxes and Charges Template",
			width=32,
		),
		Column("Cost Center", "cost_center", type="Link", options="Cost Center", width=20),
	)

	def __init__(self, company, submit=True):
		super().__init__(company, submit)
		if not frappe.get_meta("Purchase Invoice").has_field("mushak_63_no"):
			self.columns = [c for c in self.columns if c.fieldname != "mushak_63_no"]

	def get_sample(self):
		today = getdate(nowdate())
		common = dict(
			supplier=first("Supplier", {"disabled": 0}, fallback="Padma Packaging Ltd"),
			posting_date=today,
			bill_date=today,
			due_date=today,
		)
		item = self.sample_item(is_purchase_item=1)
		return [
			dict(
				invoice_no="BILL-1001",
				mushak_63_no="63-0001",
				item_code=item,
				qty=10,
				rate=450,
				tax_template=self.sample_template(),
				**common,
			),
			dict(invoice_no="BILL-1002", item_code=item, qty=2, rate=900, **common),
		]

	def get_head(self, row):
		return {
			"bill_no": row.invoice_no,
			"bill_date": row.bill_date or row.posting_date,
			"mushak_63_no": row.get("mushak_63_no"),
		}


class SalesInvoices(InvoiceHandler):
	label = "Sales Invoices"
	doctype = "Sales Invoice"
	party_field = "customer"
	template_doctype = "Sales Taxes and Charges Template"
	columns = (
		Column(
			"Invoice No",
			"invoice_no",
			True,
			"Your own number. It is kept as the customer's reference.",
			width=18,
		),
		Column("Customer", "customer", True, type="Link", options="Customer", width=30),
		Column("Posting Date", "posting_date", True, type="Date", width=14),
		Column("Due Date", "due_date", type="Date", width=14),
		Column("Item Code", "item_code", True, type="Link", options="Item", width=20),
		Column("Quantity", "qty", True, type="Float", width=12),
		Column("Rate", "rate", True, type="Currency", width=14),
		Column(
			"Tax Template", "tax_template", type="Link", options="Sales Taxes and Charges Template", width=32
		),
		Column("Cost Center", "cost_center", type="Link", options="Cost Center", width=20),
	)

	def get_sample(self):
		today = getdate(nowdate())
		common = dict(
			customer=first("Customer", {"disabled": 0}, fallback="Meghna Retail Ltd"),
			posting_date=today,
			due_date=today,
		)
		item = self.sample_item(is_sales_item=1)
		return [
			dict(
				invoice_no="INV-2001",
				item_code=item,
				qty=5,
				rate=800,
				tax_template=self.sample_template(),
				**common,
			),
			dict(invoice_no="INV-2002", item_code=item, qty=1, rate=1200, **common),
		]

	def get_head(self, row):
		return {"po_no": row.invoice_no, "po_date": row.posting_date}


class Assets(ImportHandler):
	label = "Assets"
	doctype = "Asset"
	submittable = True
	columns = (
		Column("Asset Name", "asset_name", True, width=30),
		Column("Item Code", "item_code", True, "A fixed asset item.", "Link", "Item", 20),
		Column("Location", "location", True, type="Link", options="Location", width=20),
		Column("Purchase Date", "purchase_date", True, type="Date", width=14),
		Column("Available for Use", "available_for_use_date", type="Date", width=16),
		Column("Purchase Amount", "net_purchase_amount", True, type="Currency", width=18),
		Column("Depreciated So Far", "opening_accumulated_depreciation", type="Currency", width=18),
	)
	instructions = (
		"This records assets you already owned before using the system.",
		"Create the fixed asset item and the location first.",
	)

	def get_sample(self):
		return [
			dict(
				asset_name="Delivery van 1",
				item_code=first("Item", {"is_fixed_asset": 1}, fallback="ASSET-VAN"),
				location=first("Location", {}, fallback="Head Office"),
				purchase_date=getdate(nowdate()),
				available_for_use_date=getdate(nowdate()),
				net_purchase_amount=1800000,
			),
		]

	def make_doc(self, rows):
		row = rows[0]
		doc = frappe.new_doc("Asset")
		doc.update(
			{
				c.fieldname: row.get(c.fieldname)
				for c in self.columns
				if row.get(c.fieldname) not in (None, "")
			}
		)
		doc.update(
			{
				"company": self.company,
				"asset_type": "Existing Asset",
				"available_for_use_date": row.available_for_use_date or row.purchase_date,
			}
		)
		return doc


class Employees(ImportHandler):
	label = "Employees"
	doctype = "Employee"
	columns = (
		Column("ID", "record_id", help="Only to update an employee that already exists.", width=16),
		Column("First Name", "first_name", True, width=20),
		Column("Last Name", "last_name", width=20),
		Column("Gender", "gender", True, type="Link", options="Gender", width=12),
		Column("Date of Birth", "date_of_birth", True, type="Date", width=16),
		Column("Date of Joining", "date_of_joining", True, type="Date", width=16),
		Column("Department", "department", type="Link", options="Department", width=20),
		Column("Designation", "designation", type="Link", options="Designation", width=20),
		Column("Mobile", "cell_number", width=18),
		Column("Bank Account No", "bank_ac_no", width=22),
	)

	def get_sample(self):
		gender = first("Gender", {"name": "Female"}, fallback="Female")
		return [
			dict(
				first_name="Nusrat",
				last_name="Jahan",
				gender=gender,
				date_of_birth=getdate("1992-04-12"),
				date_of_joining=getdate("2024-01-01"),
				cell_number="01700000021",
			),
		]

	def make_doc(self, rows):
		row = rows[0]
		if row.record_id and not frappe.db.exists("Employee", row.record_id):
			raise RowError(_("{0} {1} does not exist.").format(_("Employee"), row.record_id), row._row, "ID")
		doc = frappe.get_doc("Employee", row.record_id) if row.record_id else frappe.new_doc("Employee")
		doc.update(
			{
				c.fieldname: row.get(c.fieldname)
				for c in self.columns
				if c.fieldname != "record_id" and row.get(c.fieldname) not in (None, "")
			}
		)
		doc.company = self.company
		doc.status = doc.status or "Active"
		return doc


HANDLERS = {
	handler.label: handler
	for handler in (
		JournalEntries,
		OpeningBalances,
		Suppliers,
		Customers,
		Items,
		ChartOfAccounts,
		AccountCodes,
		PurchaseInvoices,
		SalesInvoices,
		Assets,
		Employees,
	)
}


def get_handler(import_type, company, submit=True):
	if import_type not in HANDLERS:
		frappe.throw(_("Choose what you are importing."))
	return HANDLERS[import_type](company, submit)
