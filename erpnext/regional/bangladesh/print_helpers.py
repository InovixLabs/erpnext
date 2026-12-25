# Copyright (c) 2026, ClickNBalance and contributors
# For license information, please see license.txt

"""Values for the Mushak print formats."""

from collections import defaultdict

import frappe
from frappe.contacts.doctype.address.address import get_default_address
from frappe.utils import flt

from erpnext.regional.bangladesh.utils import get_settings


def bd_mushak_63(doc):
	"""Lines of a sales invoice with their own supplementary duty and VAT, in company currency."""
	settings = get_settings(doc.company) or frappe._dict()
	accounts = {settings.output_vat_account: "vat", settings.sd_payable_account: "sd"}
	kinds = {tax.name: accounts[tax.account_head] for tax in doc.taxes if accounts.get(tax.account_head)}

	charged = defaultdict(lambda: frappe._dict(vat=0, sd=0, vat_rate=0, sd_rate=0))
	for row in doc.get("item_wise_tax_details") or []:
		if kind := kinds.get(row.tax_row):
			charged[row.item_row][kind] += flt(row.amount)
			charged[row.item_row][f"{kind}_rate"] = flt(row.rate)

	lines = [
		frappe._dict(
			item_name=item.item_name,
			uom=item.uom,
			qty=flt(item.qty),
			rate=flt(item.base_net_rate),
			value=flt(item.base_net_amount),
			**charged[item.name],
		)
		for item in doc.items
	]
	return frappe._dict(
		lines=lines,
		value=sum(d.value for d in lines),
		sd=sum(d.sd for d in lines),
		vat=sum(d.vat for d in lines),
		company_bin=get_bin("Company", doc.company),
		company_address=get_address(doc.get("company_address")) or get_party_address("Company", doc.company),
		customer_bin=get_bin("Customer", doc.customer),
		customer_address=get_address(doc.customer_address) or get_party_address("Customer", doc.customer),
		destination=get_address(doc.shipping_address_name) or get_address(doc.customer_address),
	)


def bd_mushak_66(doc):
	"""The deductor is the customer on certificates received, and the company on certificates issued."""
	company = frappe._dict(
		name=doc.company,
		bin=get_bin("Company", doc.company),
		address=get_party_address("Company", doc.company),
	)
	party = frappe._dict(name=doc.party_name, bin=doc.party_bin, address=doc.party_address)
	deductor, supplier = (company, party) if doc.is_issued else (party, company)
	return frappe._dict(
		deductor_name=deductor.name,
		deductor_bin=deductor.bin,
		deductor_address=deductor.address,
		supplier_name=supplier.name,
		supplier_bin=supplier.bin,
	)


def get_bin(doctype, name):
	return (
		frappe.db.get_value(doctype, name, "bin_no") if frappe.get_meta(doctype).has_field("bin_no") else None
	)


def get_party_address(doctype, name):
	return get_address(get_default_address(doctype, name))


def get_address(name):
	if not name:
		return ""
	row = frappe.db.get_value("Address", name, ["address_line1", "address_line2", "city", "pincode"]) or ()
	return ", ".join(filter(None, row))
