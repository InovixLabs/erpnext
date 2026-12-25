app_name = "erpnext"
app_title = "ClickNBalance"
app_publisher = "ClickNBalance"
app_description = """ERP made simple"""
app_icon = "fa fa-th"
app_color = "#e74c3c"
app_email = ""
app_license = "GNU General Public License (v3)"
source_link = "https://github.com/frappe/erpnext"
app_logo_url = "/assets/erpnext/images/clicknbalance-icon.svg"
app_home = "/desk/home"

add_to_apps_screen = [
	{
		"name": app_name,
		"logo": app_logo_url,
		"title": app_title,
		"route": app_home,
		"setup_wizard_text": "Let's give your business a home.",
		"has_permission": "erpnext.check_app_permission",
		"sequence_id": 1,
	}
]

# Modules that are only accessible via code and not via the UI. These modules are not shown in the sidebar or in the modules list.
code_only_modules = {
	# Integrations and Utilities are a handful of settings and tools each, so they sit in the Settings
	# sidebar with the rest of the configuration rather than taking two places in the dock.
	"ClickNBalance Integrations": ["Setup"],
	"Utilities": ["Setup"],
	"Telephony": ["Setup"],
	# Its one doctype, Communication Medium, describes how a call reaches someone, so it sits in
	# the Integrations section beside the call settings rather than in a shell of its own.
	"Communication": ["Setup"],
	"EDI": ["Setup"],
	"Bulk Transaction": ["Setup"],
	# Subcontracting is sending work out to be manufactured, so its orders and receipts live in the
	# Manufacturing sidebar.
	"Subcontracting": ["Manufacturing"],
	# Its records are country-specific tax settings and returns, so they sit with the rest of the
	# tax setup and reports in Accounts.
	"Regional": ["Accounts"],
	# Maintenance schedules and visits are after-sales upkeep of what was sold, so they sit with the
	# issues and warranty claims in Support.
	"Maintenance": ["Support"],
	# Leads and opportunities are the start of a sale, so they are a folder of the Sales sidebar.
	"CRM": ["Selling"],
	# Inspections and quality goals are a folder of the Manufacturing sidebar.
	"Quality Management": ["Manufacturing"],
	"Portal": ["Setup"],
	# HR holds the records. Everything about people is one sidebar, Employees, and everything about
	# pay is another, Payroll.
	"HR": ["HR Setup", "Payroll"],
	"Shift and Attendance": ["HR Setup"],
	"Leaves": ["HR Setup"],
	"Expenses": ["HR Setup"],
	"Recruitment": ["HR Setup"],
	"Performance": ["HR Setup"],
	"Tenure": ["HR Setup"],
	"Tax and Benefits": ["Payroll"],
}

develop_version = "17.x.x-develop"

app_include_js = ["erpnext.bundle.js", "hr.bundle.js"]
app_include_css = ["erpnext.bundle.css", "hr.bundle.css"]
web_include_css = "erpnext-web.bundle.css"
email_css = "email_erpnext.bundle.css"

app_include_icons = [
	"/assets/erpnext/icons/pos-icons.svg",
	"/assets/erpnext/icons/module-icons.svg",
	"/assets/erpnext/hr/icons/module-icons.svg",
]

web_include_icons = [
	"/assets/erpnext/icons/pos-icons.svg",
]

doctype_js = {
	"Address": "public/js/address.js",
	"Customer": [
		"public/js/party_overview.js",
		"public/js/customer_overview.js",
		"public/js/party_items.js",
	],
	"Supplier": [
		"public/js/party_overview.js",
		"public/js/supplier_overview.js",
		"public/js/party_items.js",
	],
	"Sales Order": "public/js/sales_order_proforma.js",
	"Communication": "public/js/communication.js",
	"Event": "public/js/event.js",
	"Newsletter": "public/js/newsletter.js",
	"Contact": "public/js/contact.js",
	"Employee": [
		"public/hr/js/erpnext/employee.js",
		"public/hr/js/erpnext/employee_overview.js",
	],
	"Company": "public/hr/js/erpnext/company.js",
	"Department": "public/hr/js/erpnext/department.js",
	"Timesheet": "public/hr/js/erpnext/timesheet.js",
	"Payment Entry": "public/hr/js/erpnext/payment_entry.js",
	"Journal Entry": "public/hr/js/erpnext/journal_entry.js",
	"Delivery Trip": "public/hr/js/erpnext/delivery_trip.js",
	"Bank Transaction": "public/hr/js/erpnext/bank_transaction.js",
}
doctype_list_js = {
	"Code List": [
		"edi/doctype/code_list/code_list_import.js",
	],
	"Common Code": [
		"edi/doctype/code_list/code_list_import.js",
	],
}

page_js = {"print": "public/js/print.js"}

# HR and Payroll add to these doctypes
override_doctype_class = {
	"Employee": "erpnext.hr_core.overrides.employee_master.EmployeeMaster",
	"Timesheet": "erpnext.hr_core.overrides.employee_timesheet.EmployeeTimesheet",
	"Payment Entry": "erpnext.hr_core.overrides.employee_payment_entry.EmployeePaymentEntry",
	"Project": "erpnext.hr_core.overrides.employee_project.EmployeeProject",
}

override_doctype_dashboards = {
	"Employee": "erpnext.hr_core.overrides.dashboard_overrides.get_dashboard_for_employee",
	"Holiday List": "erpnext.hr_core.overrides.dashboard_overrides.get_dashboard_for_holiday_list",
	"Task": "erpnext.hr_core.overrides.dashboard_overrides.get_dashboard_for_project",
	"Project": "erpnext.hr_core.overrides.dashboard_overrides.get_dashboard_for_project",
	"Timesheet": "erpnext.hr_core.overrides.dashboard_overrides.get_dashboard_for_timesheet",
	"Bank Account": "erpnext.hr_core.overrides.dashboard_overrides.get_dashboard_for_bank_account",
}

extend_doctype_class = {
	"Address": "erpnext.accounts.custom.address.ERPNextAddress",
	# modules that are off in Module Settings are hidden from every user
	"User": "erpnext.setup.module_switches.ModuleSwitchUser",
}

override_whitelisted_methods = {
	"frappe.desk.desktop.get_desktop_page": "erpnext.setup.module_switches.get_desktop_page",
	"frappe.www.contact.send_message": "erpnext.templates.utils.send_message",
	"erpnext.accounts.doctype.accounting_dimension.accounting_dimension.get_dimensions": "erpnext.accounts.doctype.accounting_dimension.accounting_dimension.get_dimensions_for_user",
}

welcome_email = "erpnext.setup.utils.welcome_email"

# setup wizard
setup_wizard_requires = "assets/erpnext/js/setup_wizard.js"
setup_wizard_stages = [
	"erpnext.setup.setup_wizard.setup_wizard.get_setup_stages",
	"erpnext.hr_core.setup_wizard.get_setup_stages",
]

after_install = "erpnext.setup.install.after_install"
after_migrate = [
	"erpnext.setup.install.remove_external_docs_links",
	"erpnext.hr_core.setup.update_select_perm_after_install",
]

after_app_install = "erpnext.setup.install.after_app_install"
after_app_uninstall = "erpnext.setup.install.after_app_uninstall"
before_app_uninstall = "erpnext.setup.install.before_app_uninstall"

# patches that must stop the migration when they fail, even with `bench migrate --skip-failing`
never_skip_patches = [
	"erpnext.patches.v16_0.update_serial_batch_entries",
	"erpnext.patches.v16_0.move_sub_assembly_rate_setting_to_bom_item",
]

boot_session = "erpnext.startup.boot.boot_session"
notification_config = "erpnext.startup.notifications.get_notification_config"
get_help_messages = "erpnext.utilities.activation.get_help_messages"
filters_config = "erpnext.startup.filters.get_filters_config"
additional_print_settings = "erpnext.controllers.print_settings.get_print_settings"

on_session_creation = "erpnext.portal.utils.create_customer_or_supplier"

treeviews = [
	"Account",
	"Cost Center",
	"Warehouse",
	"Item Group",
	"Customer Group",
	"Supplier Group",
	"Sales Person",
	"Territory",
	"Department",
]

demo_master_doctypes = [
	"item_group",
	"item",
	"customer_group",
	"supplier_group",
	"customer",
	"supplier",
]

jinja = {
	"methods": [
		"erpnext.stock.serial_batch_bundle.get_serial_or_batch_nos",
		"erpnext.regional.bangladesh.print_helpers.bd_mushak_63",
		"erpnext.regional.bangladesh.print_helpers.bd_mushak_66",
	],
}

# website
webform_list_context = "erpnext.controllers.website_list_for_contact.get_webform_list_context"

calendars = ["Task", "Work Order", "Sales Order", "Holiday List", "ToDo", "Leave Application"]

website_generators = ["BOM", "Sales Partner", "Job Opening"]

website_context = {
	"favicon": "/assets/erpnext/images/clicknbalance-icon.svg",
	"splash_image": "/assets/erpnext/images/clicknbalance-logo.svg",
}

# nosemgrep
website_route_rules = [
	{"from_route": "/orders", "to_route": "Sales Order"},
	{
		"from_route": "/orders/<path:name>",
		"to_route": "order",
		"defaults": {"doctype": "Sales Order", "parents": [{"label": "Orders", "route": "orders"}]},
	},
	{"from_route": "/invoices", "to_route": "Sales Invoice"},
	{
		"from_route": "/invoices/<path:name>",
		"to_route": "order",
		"defaults": {
			"doctype": "Sales Invoice",
			"parents": [{"label": "Invoices", "route": "invoices"}],
		},
	},
	{"from_route": "/supplier-quotations", "to_route": "Supplier Quotation"},
	{
		"from_route": "/supplier-quotations/<path:name>",
		"to_route": "order",
		"defaults": {
			"doctype": "Supplier Quotation",
			"parents": [{"label": "Supplier Quotation", "route": "supplier-quotations"}],
		},
	},
	{"from_route": "/purchase-orders", "to_route": "Purchase Order"},
	{
		"from_route": "/purchase-orders/<path:name>",
		"to_route": "order",
		"defaults": {
			"doctype": "Purchase Order",
			"parents": [{"label": "Purchase Order", "route": "purchase-orders"}],
		},
	},
	{
		"from_route": "/purchase-orders/<path:name>",
		"to_route": "order",
		"defaults": {
			"doctype": "Purchase Order",
			"parents": [{"label": "Purchase Order", "route": "purchase-orders"}],
		},
	},
	{"from_route": "/purchase-invoices", "to_route": "Purchase Invoice"},
	{
		"from_route": "/purchase-invoices/<path:name>",
		"to_route": "order",
		"defaults": {
			"doctype": "Purchase Invoice",
			"parents": [{"label": "Purchase Invoice", "route": "purchase-invoices"}],
		},
	},
	{"from_route": "/quotations", "to_route": "Quotation"},
	{
		"from_route": "/quotations/<path:name>",
		"to_route": "order",
		"defaults": {
			"doctype": "Quotation",
			"parents": [{"label": "Quotations", "route": "quotations"}],
		},
	},
	{"from_route": "/shipments", "to_route": "Delivery Note"},
	{
		"from_route": "/shipments/<path:name>",
		"to_route": "order",
		"defaults": {
			"doctype": "Delivery Note",
			"parents": [{"label": "Shipments", "route": "shipments"}],
		},
	},
	{"from_route": "/rfq", "to_route": "Request for Quotation"},
	{
		"from_route": "/rfq/<path:name>",
		"to_route": "rfq",
		"defaults": {
			"doctype": "Request for Quotation",
			"parents": [{"label": "Request for Quotation", "route": "rfq"}],
		},
	},
	{"from_route": "/addresses", "to_route": "Address"},
	{
		"from_route": "/addresses/<path:name>",
		"to_route": "addresses",
		"defaults": {"doctype": "Address", "parents": [{"label": "Addresses", "route": "addresses"}]},
	},
	{"from_route": "/boms", "to_route": "BOM"},
	{"from_route": "/timesheets", "to_route": "Timesheet"},
	{"from_route": "/material-requests", "to_route": "Material Request"},
	{
		"from_route": "/material-requests/<path:name>",
		"to_route": "material_request_info",
		"defaults": {
			"doctype": "Material Request",
			"parents": [{"label": "Material Request", "route": "material-requests"}],
		},
	},
	{"from_route": "/project", "to_route": "Project"},
	{"from_route": "/tasks", "to_route": "Task"},
	{"from_route": "/banking/<path:app_path>", "to_route": "banking"},
	{"from_route": "/employee-app", "to_route": "employee_app"},
	{"from_route": "/employee-app/<path:app_path>", "to_route": "employee_app"},
	{"from_route": "/hr/<path:app_path>", "to_route": "roster"},
]

standard_navbar_items = [
	{
		"item_label": "Delete Demo Data",
		"item_type": "Action",
		"action": "erpnext.demo.clear_demo();",
		"is_standard": 1,
		"condition": "eval: frappe.boot.sysdefaults.demo_company && frappe.boot.sysdefaults.demo_company.length > 0",
		"icon": "trash",
	},
]

standard_portal_menu_items = [
	{"title": "Projects", "route": "/project", "reference_doctype": "Project", "role": "Customer"},
	{
		"title": "Request for Quotations",
		"route": "/rfq",
		"reference_doctype": "Request for Quotation",
		"role": "Supplier",
	},
	{
		"title": "Supplier Quotation",
		"route": "/supplier-quotations",
		"reference_doctype": "Supplier Quotation",
		"role": "Supplier",
	},
	{
		"title": "Purchase Orders",
		"route": "/purchase-orders",
		"reference_doctype": "Purchase Order",
		"role": "Supplier",
	},
	{
		"title": "Purchase Invoices",
		"route": "/purchase-invoices",
		"reference_doctype": "Purchase Invoice",
		"role": "Supplier",
	},
	{
		"title": "Quotations",
		"route": "/quotations",
		"reference_doctype": "Quotation",
		"role": "Customer",
	},
	{
		"title": "Orders",
		"route": "/orders",
		"reference_doctype": "Sales Order",
		"role": "Customer",
	},
	{
		"title": "Invoices",
		"route": "/invoices",
		"reference_doctype": "Sales Invoice",
		"role": "Customer",
	},
	{
		"title": "Shipments",
		"route": "/shipments",
		"reference_doctype": "Delivery Note",
		"role": "Customer",
	},
	{"title": "Issues", "route": "/issues", "reference_doctype": "Issue", "role": "Customer"},
	{"title": "Addresses", "route": "/addresses", "reference_doctype": "Address", "role": "Customer"},
	{
		"title": "Timesheets",
		"route": "/timesheets",
		"reference_doctype": "Timesheet",
		"role": "Customer",
	},
	{"title": "Newsletter", "route": "/newsletters", "reference_doctype": "Newsletter"},
	{
		"title": "Material Request",
		"route": "/material-requests",
		"reference_doctype": "Material Request",
		"role": "Customer",
	},
	{"title": "Appointment Booking", "route": "/book_appointment"},
]

sounds = [
	{"name": "incoming-call", "src": "/assets/erpnext/sounds/incoming-call.mp3", "volume": 0.2},
	{"name": "call-disconnect", "src": "/assets/erpnext/sounds/call-disconnect.mp3", "volume": 0.2},
	{"name": "numpad-touch", "src": "/assets/erpnext/sounds/numpad-touch.mp3", "volume": 0.8},
]

has_upload_permission = {"Employee": "erpnext.setup.doctype.employee.employee.has_upload_permission"}

permission_query_conditions = {
	"Employee": "erpnext.setup.doctype.employee.employee.get_permission_query_conditions",
	"Asset Activity": "erpnext.assets.doctype.asset_activity.asset_activity.get_permission_query_conditions",
	"Contract": "erpnext.crm.doctype.contract.contract.get_permission_query_conditions",
	"Item": "erpnext.stock.doctype.company_restriction.company_restriction.get_permission_query_conditions",
	"Customer": "erpnext.stock.doctype.company_restriction.company_restriction.get_permission_query_conditions",
	"Supplier": "erpnext.stock.doctype.company_restriction.company_restriction.get_permission_query_conditions",
	"Voice Call Settings": "erpnext.telephony.doctype.voice_call_settings.voice_call_settings.get_permission_query_conditions",
	"Call Log": "erpnext.telephony.doctype.call_log.call_log.get_permission_query_conditions",
	"Activity Cost": "erpnext.controllers.linked_company_permission.get_permission_query_conditions",
	"Asset Maintenance Log": "erpnext.controllers.linked_company_permission.get_permission_query_conditions",
	"Asset Shift Allocation": "erpnext.controllers.linked_company_permission.get_permission_query_conditions",
	"Bank Guarantee": "erpnext.controllers.linked_company_permission.get_permission_query_conditions",
	"Delivery Schedule Item": "erpnext.controllers.linked_company_permission.get_permission_query_conditions",
	"Packing Slip": "erpnext.controllers.linked_company_permission.get_permission_query_conditions",
	"Process Payment Reconciliation Log": "erpnext.controllers.linked_company_permission.get_permission_query_conditions",
	"Process Period Closing Voucher": "erpnext.controllers.linked_company_permission.get_permission_query_conditions",
	"Process Subscription": "erpnext.controllers.linked_company_permission.get_permission_query_conditions",
	"Project Update": "erpnext.controllers.linked_company_permission.get_permission_query_conditions",
	"*": "erpnext.stock.doctype.company_restriction.company_restriction.get_inherited_permission_query_conditions",
}

has_permission = {
	"Employee": "erpnext.setup.doctype.employee.employee.has_permission",
	"Asset Activity": "erpnext.assets.doctype.asset_activity.asset_activity.has_permission",
	"Contract": "erpnext.crm.doctype.contract.contract.has_permission",
	"Item": "erpnext.stock.doctype.company_restriction.company_restriction.has_permission",
	"Customer": "erpnext.stock.doctype.company_restriction.company_restriction.has_permission",
	"Supplier": "erpnext.stock.doctype.company_restriction.company_restriction.has_permission",
	"Voice Call Settings": "erpnext.telephony.doctype.voice_call_settings.voice_call_settings.has_permission",
	"Call Log": "erpnext.telephony.doctype.call_log.call_log.has_permission",
	"Activity Cost": "erpnext.controllers.linked_company_permission.has_permission",
	"Asset Maintenance Log": "erpnext.controllers.linked_company_permission.has_permission",
	"Asset Shift Allocation": "erpnext.controllers.linked_company_permission.has_permission",
	"Bank Guarantee": "erpnext.controllers.linked_company_permission.has_permission",
	"Delivery Schedule Item": "erpnext.controllers.linked_company_permission.has_permission",
	"Packing Slip": "erpnext.controllers.linked_company_permission.has_permission",
	"Process Payment Reconciliation Log": "erpnext.controllers.linked_company_permission.has_permission",
	"Process Period Closing Voucher": "erpnext.controllers.linked_company_permission.has_permission",
	"Process Subscription": "erpnext.controllers.linked_company_permission.has_permission",
	"Project Update": "erpnext.controllers.linked_company_permission.has_permission",
	"*": "erpnext.stock.doctype.company_restriction.company_restriction.has_inherited_permission",
}

has_website_permission = {
	"Sales Order": "erpnext.controllers.website_list_for_contact.has_website_permission",
	"Quotation": "erpnext.controllers.website_list_for_contact.has_website_permission",
	"Sales Invoice": "erpnext.controllers.website_list_for_contact.has_website_permission",
	"Supplier Quotation": "erpnext.controllers.website_list_for_contact.has_website_permission",
	"Purchase Order": "erpnext.controllers.website_list_for_contact.has_website_permission",
	"Purchase Invoice": "erpnext.controllers.website_list_for_contact.has_website_permission",
	"Material Request": "erpnext.controllers.website_list_for_contact.has_website_permission",
	"Delivery Note": "erpnext.controllers.website_list_for_contact.has_website_permission",
	"Issue": "erpnext.support.doctype.issue.issue.has_website_permission",
	"Timesheet": "erpnext.controllers.website_list_for_contact.has_website_permission",
}


period_closing_doctypes = [
	"Sales Invoice",
	"Purchase Invoice",
	"Journal Entry",
	"Bank Clearance",
	"Stock Entry",
	"Dunning",
	"Invoice Discounting",
	"Payment Entry",
	"Period Closing Voucher",
	"Process Deferred Accounting",
	"Asset",
	"Asset Capitalization",
	"Asset Repair",
	"Delivery Note",
	"Landed Cost Voucher",
	"Purchase Receipt",
	"Stock Reconciliation",
	"Subcontracting Receipt",
	"Payroll Entry",
]

sqlite_search = ["erpnext.stock.doctype.item.item_search.ItemSearch"]

doc_events = {
	"*": {
		"validate": [
			"erpnext.support.doctype.service_level_agreement.service_level_agreement.apply",
			"erpnext.setup.doctype.transaction_deletion_record.transaction_deletion_record.check_for_running_deletion_job",
			"erpnext.stock.doctype.company_restriction.company_restriction.validate_transaction_company",
		],
	},
	tuple(period_closing_doctypes): {
		"validate": "erpnext.accounts.doctype.accounting_period.accounting_period.validate_accounting_period_on_doc_save",
	},
	("Item", "Customer", "Supplier"): {
		"validate": "erpnext.stock.doctype.company_restriction.company_restriction.validate_allowed_companies",
	},
	"User": {
		"before_validate": "erpnext.setup.default_menu.set_menu_of_role_profile",
		"after_insert": "frappe.contacts.doctype.contact.contact.update_contact",
		"validate": [
			"erpnext.setup.doctype.employee.employee.validate_employee_role",
			"erpnext.hr_core.overrides.employee_master.update_approver_user_roles",
		],
		"on_update": "erpnext.portal.utils.set_default_role",
	},
	"Communication": {
		"on_update": [
			"erpnext.support.doctype.service_level_agreement.service_level_agreement.on_communication_update",
			"erpnext.support.doctype.issue.issue.set_first_response_time",
			"erpnext.support.doctype.issue.issue.reopen_issue_without_sla",
		],
		"after_insert": [
			"erpnext.crm.utils.link_communications_with_prospect",
			"erpnext.crm.utils.update_modified_timestamp",
		],
	},
	"Event": {
		"after_insert": "erpnext.crm.utils.link_events_with_prospect",
	},
	("Supplier", "Customer"): {
		"validate": "erpnext.regional.bangladesh.utils.validate_party",
	},
	("Purchase Invoice", "Payment Entry", "Journal Entry"): {
		"before_validate": "erpnext.regional.bangladesh.utils.set_withholding_group",
	},
	("Purchase Invoice", "Sales Invoice"): {
		"before_cancel": "erpnext.regional.bangladesh.utils.validate_certified_invoice",
	},
	"Contact Us Settings": {
		"on_update": "erpnext.crm.utils.disable_opportunity_creation_on_contact_us_disabled",
	},
	"Sales Invoice": {
		"on_submit": [
			"erpnext.regional.italy.utils.sales_invoice_on_submit",
		],
		"on_cancel": [
			"erpnext.regional.italy.utils.sales_invoice_on_cancel",
		],
		"on_trash": "erpnext.regional.check_deletion_permission",
	},
	"Purchase Invoice": {
		"validate": [
			"erpnext.regional.united_arab_emirates.utils.update_grand_total_for_rcm",
			"erpnext.regional.united_arab_emirates.utils.validate_returns",
		],
	},
	"Payment Entry": {
		"on_trash": "erpnext.regional.check_deletion_permission",
		"on_submit": "erpnext.hr.doctype.expense_claim.expense_claim.update_payment_for_expense_claim",
		"on_cancel": "erpnext.hr.doctype.expense_claim.expense_claim.update_payment_for_expense_claim",
		"on_update_after_submit": "erpnext.hr.doctype.expense_claim.expense_claim.update_payment_for_expense_claim",
	},
	"Company": {
		"after_rename": "erpnext.regional.rename_vat_settings",
		"on_trash": [
			"erpnext.regional.bangladesh.utils.delete_settings",
			"erpnext.hr_core.overrides.company.handle_linked_docs",
		],
		"validate": "erpnext.hr_core.overrides.company.validate_default_accounts",
		"on_update": [
			"erpnext.hr_core.overrides.company.make_company_fixtures",
			"erpnext.hr_core.overrides.company.set_default_hr_accounts",
			"erpnext.hr_core.overrides.company.set_expense_claim_type_accounts",
		],
	},
	"Address": {
		"validate": [
			"erpnext.regional.italy.utils.set_state_code",
		],
	},
	"Contact": {
		"on_trash": "erpnext.support.doctype.issue.issue.update_issue",
		"on_update": "erpnext.telephony.doctype.call_log.call_log.link_existing_conversations",
		"validate": ["erpnext.crm.utils.update_lead_phone_numbers"],
	},
	"Lead": {
		"on_update": "erpnext.telephony.doctype.call_log.call_log.link_existing_conversations",
	},
	"Email Unsubscribe": {
		"after_insert": "erpnext.crm.doctype.email_campaign.email_campaign.unsubscribe_recipient"
	},
	"Integration Request": {
		"validate": "erpnext.accounts.doctype.payment_request.payment_request.validate_payment"
	},
	"Holiday List": {
		"on_update": "erpnext.hr_core.utils.holiday_list.invalidate_cache",
		"on_trash": "erpnext.hr_core.utils.holiday_list.invalidate_cache",
	},
	"Timesheet": {
		"validate": "erpnext.hr.utils.validate_active_employee",
	},
	"Unreconcile Payment": {
		"on_submit": "erpnext.hr.doctype.expense_claim.expense_claim.update_payment_for_expense_claim",
	},
	"Journal Entry": {
		"validate": "erpnext.hr.doctype.expense_claim.expense_claim.validate_expense_claim_in_jv",
		"on_submit": [
			"erpnext.hr.doctype.expense_claim.expense_claim.update_payment_for_expense_claim",
			"erpnext.hr.doctype.full_and_final_statement.full_and_final_statement.update_full_and_final_statement_status",
			"erpnext.payroll.doctype.salary_withholding.salary_withholding.update_salary_withholding_payment_status",
		],
		"on_update_after_submit": "erpnext.hr.doctype.expense_claim.expense_claim.update_payment_for_expense_claim",
		"on_cancel": [
			"erpnext.hr.doctype.expense_claim.expense_claim.update_payment_for_expense_claim",
			"erpnext.payroll.doctype.salary_slip.salary_slip.unlink_ref_doc_from_salary_slip",
			"erpnext.hr.doctype.full_and_final_statement.full_and_final_statement.update_full_and_final_statement_status",
			"erpnext.payroll.doctype.salary_withholding.salary_withholding.update_salary_withholding_payment_status",
		],
	},
	"Loan": {
		"validate": "erpnext.hr.utils.validate_loan_repay_from_salary",
	},
	"Employee": {
		"validate": "erpnext.hr_core.overrides.employee_master.validate_onboarding_process",
		"on_update": [
			"erpnext.hr_core.overrides.employee_master.update_approver_role",
			"erpnext.hr_core.overrides.employee_master.publish_update",
		],
		"after_insert": [
			"erpnext.hr_core.overrides.employee_master.update_job_applicant_and_offer",
		],
		"on_trash": "erpnext.hr_core.overrides.employee_master.update_employee_transfer",
		"after_delete": "erpnext.hr_core.overrides.employee_master.publish_update",
	},
	"Project": {
		"validate": "erpnext.hr_core.controllers.employee_boarding_controller.update_employee_boarding_status",
	},
	"Task": {
		"on_update": "erpnext.hr_core.controllers.employee_boarding_controller.update_task",
	},
}

# function should expect the variable and doc as arguments
naming_series_variables_list = ["FY", "TFY", "ABBR", "MM", "DD", "YY", "YYYY", "JJJ", "WW"]
naming_series_variables = {
	variable: "erpnext.accounts.utils.parse_naming_series_variable"
	for variable in naming_series_variables_list
}

auto_cancel_exempted_doctypes = [
	# On cancel event Payment Entry will be exempted and all linked submittable doctype will get cancelled.
	# to maintain data integrity we exempted payment entry. it will un-link when sales invoice get cancelled.
	# if payment entry not in auto cancel exempted doctypes it will cancel payment entry.
	"Payment Entry",
	# Reverse ledger entries are created instead to ensure ledger immutability.
	"GL Entry",
	"Stock Ledger Entry",
	"Payment Ledger Entry",
	"Advance Payment Ledger Entry",
	# May be linked to Period Closing Voucher, but cancelled with custom logic in PCV.
	# This is better to avoid stale docs when cancelling PCV from backend.
	"Account Closing Balance",
]

scheduler_events = {
	"cron": {
		"0/15 * * * *": [
			"erpnext.manufacturing.doctype.bom_update_log.bom_update_log.resume_bom_cost_update_jobs",
			"erpnext.stock.doctype.repost_item_valuation.repost_item_valuation.run_parallel_reposting",
		],
		# Hourly but offset by 30 minutes
		"30 * * * *": [
			"erpnext.accounts.doctype.gl_entry.gl_entry.rename_gle_sle_docs",
		],
		# Daily but offset by 45 minutes
		"45 0 * * *": [],
	},
	"hourly": [
		"erpnext.projects.doctype.project.project.hourly_reminder",
		"erpnext.support.doctype.service_level_agreement.service_level_agreement.fail_overdue_agreements",
	],
	"hourly_long": [
		"erpnext.hr.doctype.shift_type.shift_type.update_last_sync_of_checkin",
		"erpnext.hr.doctype.shift_type.shift_type.process_auto_attendance_for_all_shifts",
		"erpnext.hr.doctype.shift_schedule_assignment.shift_schedule_assignment.process_auto_shift_creation",
	],
	"hourly_maintenance": [
		"erpnext.crm.doctype.appointment.appointment.handle_expired_unverified_appointments",
		"erpnext.stock.doctype.repost_item_valuation.repost_item_valuation.repost_entries",
		"erpnext.utilities.bulk_transaction.retry",
		"erpnext.projects.doctype.project.project.collect_project_status",
		"erpnext.projects.doctype.project.project.project_status_update_reminder",
		"erpnext.clicknbalance_integrations.doctype.plaid_settings.plaid_settings.automatic_synchronization",
		"erpnext.utilities.doctype.video.video.update_youtube_data",
		"erpnext.accounts.doctype.bank_transaction_rule.bank_transaction_rule.scheduler_run_rule_evaluation",
	],
	"daily": [
		"erpnext.hr_core.controllers.employee_reminders.send_birthday_reminders",
		"erpnext.hr_core.controllers.employee_reminders.send_work_anniversary_reminders",
		"erpnext.hr.doctype.interview.interview.send_daily_feedback_reminder",
		"erpnext.hr.doctype.shift_assignment.shift_assignment.mark_expired_shift_assignments_as_inactive",
		"erpnext.hr.doctype.job_opening.job_opening.close_expired_job_openings",
	],
	"daily_long": [
		"erpnext.hr.doctype.leave_ledger_entry.leave_ledger_entry.process_expired_allocation",
		"erpnext.hr.utils.generate_leave_encashment",
		"erpnext.hr.utils.allocate_earned_leaves",
	],
	"daily_maintenance": [
		"erpnext.support.doctype.issue.issue.auto_close_tickets",
		"erpnext.crm.doctype.opportunity.opportunity.auto_close_opportunity",
		"erpnext.controllers.accounts_controller.update_invoice_status",
		"erpnext.accounts.doctype.fiscal_year.fiscal_year.auto_create_fiscal_year",
		"erpnext.projects.doctype.task.task.set_tasks_as_overdue",
		"erpnext.stock.doctype.serial_no.serial_no.update_maintenance_status",
		"erpnext.buying.doctype.supplier_scorecard.supplier_scorecard.refresh_scorecards",
		"erpnext.setup.doctype.company.company.cache_companies_monthly_sales_history",
		"erpnext.assets.doctype.asset.asset.update_maintenance_status",
		"erpnext.assets.doctype.asset.asset.make_post_gl_entry",
		"erpnext.crm.doctype.contract.contract.update_status_for_contracts",
		"erpnext.projects.doctype.project.project.update_project_sales_billing",
		"erpnext.projects.doctype.project.project.send_project_status_email_to_users",
		"erpnext.quality_management.doctype.quality_review.quality_review.review",
		"erpnext.support.doctype.service_level_agreement.service_level_agreement.check_agreement_status",
		"erpnext.crm.doctype.email_campaign.email_campaign.send_email_to_leads_or_contacts",
		"erpnext.crm.doctype.email_campaign.email_campaign.set_email_campaign_status",
		"erpnext.selling.doctype.quotation.quotation.set_expired_status",
		"erpnext.buying.doctype.supplier_quotation.supplier_quotation.set_expired_status",
		"erpnext.accounts.doctype.process_statement_of_accounts.process_statement_of_accounts.send_auto_email",
		"erpnext.accounts.utils.auto_create_exchange_rate_revaluation_daily",
		"erpnext.accounts.utils.run_ledger_health_checks",
		"erpnext.assets.doctype.asset_maintenance_log.asset_maintenance_log.update_asset_maintenance_log_status",
		"erpnext.stock.reorder_item.reorder_item",
		"erpnext.accounts.doctype.process_subscription.process_subscription.create_subscription_process",
		"erpnext.setup.doctype.email_digest.email_digest.send",
		"erpnext.manufacturing.doctype.bom_update_tool.bom_update_tool.auto_update_latest_price_in_all_boms",
		"erpnext.crm.utils.open_leads_opportunities_based_on_todays_event",
		"erpnext.assets.doctype.asset.depreciation.post_depreciation_entries",
	],
	"weekly": [
		"erpnext.accounts.utils.auto_create_exchange_rate_revaluation_weekly",
		"erpnext.stock.stock_ledger_audit.audit_stock_ledger_entries",
		"erpnext.hr_core.controllers.employee_reminders.send_reminders_in_advance_weekly",
	],
	"monthly_long": [
		"erpnext.accounts.deferred_revenue.process_deferred_accounting",
		"erpnext.accounts.utils.auto_create_exchange_rate_revaluation_monthly",
	],
	"all": [
		"erpnext.hr.doctype.interview.interview.send_interview_reminder",
	],
	"monthly": [
		"erpnext.hr_core.controllers.employee_reminders.send_reminders_in_advance_monthly",
	],
}

after_request = ["erpnext.setup.utils.strip_frappe_page_comment"]

email_brand_image = "assets/erpnext/images/clicknbalance-logo.png"

default_mail_footer = """
	<span>Sent via ClickNBalance</span>
"""

get_translated_dict = {("doctype", "Global Defaults"): "frappe.geo.country_info.get_translated_dict"}

bot_parsers = [
	"erpnext.utilities.bot.FindItemBot",
]

get_site_info = "erpnext.utilities.get_site_info"

payment_gateway_enabled = "erpnext.accounts.utils.create_payment_gateway_account"

communication_doctypes = ["Customer", "Supplier"]

advance_payment_receivable_doctypes = ["Sales Order"]
advance_payment_payable_doctypes = ["Purchase Order", "Leave Encashment", "Gratuity", "Employee Advance"]

invoice_doctypes = ["Sales Invoice", "Purchase Invoice", "Expense Claim"]

bank_reconciliation_doctypes = [
	"Payment Entry",
	"Journal Entry",
	"Purchase Invoice",
	"Sales Invoice",
	"Expense Claim",
]

accounting_dimension_doctypes = [
	"GL Entry",
	"Payment Ledger Entry",
	"Sales Invoice",
	"Purchase Invoice",
	"Payment Entry",
	"Asset",
	"Stock Entry",
	"Budget",
	"Delivery Note",
	"Sales Invoice Item",
	"Purchase Invoice Item",
	"Purchase Order Item",
	"Sales Order Item",
	"Journal Entry Account",
	"Journal Entry Template Account",
	"Material Request Item",
	"Delivery Note Item",
	"Purchase Receipt Item",
	"Stock Entry Detail",
	"Payment Entry Deduction",
	"Sales Taxes and Charges",
	"Purchase Taxes and Charges",
	"Shipping Rule",
	"Landed Cost Item",
	"Landed Cost Taxes and Charges",
	"Asset Value Adjustment",
	"Asset Repair",
	"Asset Capitalization",
	"Loyalty Program",
	"Stock Reconciliation",
	"POS Profile",
	"Opening Invoice Creation Tool",
	"Opening Invoice Creation Tool Item",
	"Subscription",
	"Subscription Plan",
	"POS Invoice",
	"POS Invoice Item",
	"Purchase Order",
	"Purchase Receipt",
	"Sales Order",
	"Subcontracting Order",
	"Subcontracting Order Item",
	"Subcontracting Receipt",
	"Subcontracting Receipt Item",
	"Account Closing Balance",
	"Supplier Quotation",
	"Supplier Quotation Item",
	"Request for Quotation Item",
	"Payment Reconciliation",
	"Payment Reconciliation Allocation",
	"Payment Request",
	"Asset Movement Item",
	"Asset Depreciation Schedule",
	"Advance Taxes and Charges",
	"Expense Claim",
	"Expense Claim Detail",
	"Expense Taxes and Charges",
	"Payroll Entry",
	"Leave Encashment",
]

subscription_doctypes = ["Sales Invoice", "Purchase Invoice", "Payment Request", "POS Invoice"]

get_matching_queries = [
	"erpnext.accounts.doctype.bank_reconciliation_tool.bank_reconciliation_tool.get_matching_queries",
	"erpnext.hr.utils.get_matching_queries",
]

get_amounts_not_reflected_in_system_for_bank_reconciliation_statement = "erpnext.accounts.report.bank_reconciliation_statement.bank_reconciliation_statement.get_amounts_not_reflected_in_system_for_bank_reconciliation_statement"

get_payment_entries_for_bank_clearance = (
	"erpnext.accounts.doctype.bank_clearance.bank_clearance.get_payment_entries_for_bank_clearance"
)

get_entries_for_bank_clearance_summary = "erpnext.accounts.report.bank_clearance_summary.bank_clearance_summary.get_entries_for_bank_clearance_summary"

get_entries_for_bank_reconciliation_statement = "erpnext.accounts.report.bank_reconciliation_statement.bank_reconciliation_statement.get_entries_for_bank_reconciliation_statement"

# settings that stay when a company's transactions are deleted
company_data_to_be_ignored = [
	"Bangladesh Tax Settings",
	"Salary Component Account",
	"Expense Claim Account",
	"Salary Structure",
	"Salary Structure Assignment",
	"Payroll Period",
	"Income Tax Slab",
	"Leave Period",
	"Leave Policy Assignment",
	"Employee Onboarding Template",
	"Employee Separation Template",
]

regional_overrides = {
	"Bangladesh": {
		"erpnext.controllers.accounts_controller.validate_regional": "erpnext.regional.bangladesh.utils.apply_vds",
		"erpnext.payroll.doctype.income_tax_slab.income_tax_slab.apply_surcharge_with_marginal_relief": "erpnext.regional.bangladesh.payroll.apply_salary_exemption",
	},
	"France": {"erpnext.tests.test_regional.test_method": "erpnext.regional.france.utils.test_method"},
	"United Arab Emirates": {
		"erpnext.controllers.taxes_and_totals.update_itemised_tax_data": "erpnext.regional.united_arab_emirates.utils.update_itemised_tax_data",
		"erpnext.accounts.doctype.purchase_invoice.purchase_invoice.make_regional_gl_entries": "erpnext.regional.united_arab_emirates.utils.make_regional_gl_entries",
	},
	"Saudi Arabia": {
		"erpnext.controllers.taxes_and_totals.update_itemised_tax_data": "erpnext.regional.united_arab_emirates.utils.update_itemised_tax_data"
	},
	"Italy": {
		"erpnext.controllers.taxes_and_totals.update_itemised_tax_data": "erpnext.regional.italy.utils.update_itemised_tax_data",
		"erpnext.controllers.accounts_controller.validate_regional": "erpnext.regional.italy.utils.sales_invoice_validate",
	},
	"India": {
		"erpnext.hr.utils.calculate_annual_eligible_hra_exemption": "erpnext.hr_core.regional.india.utils.calculate_annual_eligible_hra_exemption",
		"erpnext.hr.utils.calculate_hra_exemption_for_period": "erpnext.hr_core.regional.india.utils.calculate_hra_exemption_for_period",
		"erpnext.hr.utils.calculate_tax_with_marginal_relief": "erpnext.hr_core.regional.india.utils.calculate_tax_with_marginal_relief",
	},
}
user_data_fields = [
	{
		"doctype": "Lead",
		"filter_by": "email_id",
		"redact_fields": ["phone", "mobile_no", "fax", "website", "lead_name"],
	},
	{
		"doctype": "Opportunity",
		"filter_by": "contact_email",
		"redact_fields": ["contact_mobile", "contact_display", "customer_name"],
	},
]


# ClickNBalance doctypes for Global Search
global_search_doctypes = {
	"Default": [
		{"doctype": "Customer", "index": 0},
		{"doctype": "Supplier", "index": 1},
		{"doctype": "Item", "index": 2},
		{"doctype": "Sales Invoice", "index": 3},
		{"doctype": "Purchase Invoice", "index": 4},
		{"doctype": "Sales Order", "index": 5},
		{"doctype": "Purchase Order", "index": 6},
		{"doctype": "Quotation", "index": 7},
		{"doctype": "Delivery Note", "index": 8},
		{"doctype": "Purchase Receipt", "index": 9},
		{"doctype": "Payment Entry", "index": 10},
		{"doctype": "Journal Entry", "index": 11},
		{"doctype": "Lead", "index": 12},
		{"doctype": "Opportunity", "index": 13},
		{"doctype": "Supplier Quotation", "index": 14},
		{"doctype": "Material Request", "index": 15},
		{"doctype": "Stock Entry", "index": 16},
		{"doctype": "Work Order", "index": 17},
		{"doctype": "BOM", "index": 18},
		{"doctype": "Project", "index": 19},
		{"doctype": "Task", "index": 20},
		{"doctype": "Issue", "index": 21},
		{"doctype": "Asset", "index": 22},
		{"doctype": "Serial No", "index": 23},
		{"doctype": "Batch", "index": 24},
		{"doctype": "Employee", "index": 25},
		{"doctype": "Salary Slip", "index": 26},
		{"doctype": "Leave Application", "index": 27},
		{"doctype": "Expense Claim", "index": 28},
		{"doctype": "Employee Grade", "index": 29},
		{"doctype": "Job Opening", "index": 30},
		{"doctype": "Job Applicant", "index": 31},
		{"doctype": "Job Offer", "index": 32},
		{"doctype": "Salary Structure Assignment", "index": 33},
		{"doctype": "Appraisal", "index": 34},
	],
}

ignore_links_on_delete = [
	"Asset Activity",
	"Tax Withholding Entry",
	"PWA Notification",
]

additional_timeline_content = {"*": ["erpnext.telephony.doctype.call_log.call_log.get_linked_call_logs"]}


# everyday words, such as payslip or challan, that open the right screen from the search bar
awesomebar_search = ["erpnext.utilities.search_words.search"]

extend_bootinfo = [
	"erpnext.support.doctype.service_level_agreement.service_level_agreement.add_sla_doctypes",
	"erpnext.startup.boot.bootinfo",
	"erpnext.setup.module_switches.add_to_boot",
]


default_log_clearing_doctypes = {
	"Repost Item Valuation": 60,
}

export_python_type_annotations = True

# Send non-GET requests for ClickNBalance's endpoints as native `application/json`
# bodies instead of form-encoded, per-key JSON-stringified values.
use_json_request_body = True

fields_for_group_similar_items = ["qty", "amount"]

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
ignore_translatable_strings_from = ["frappe"]
require_type_annotated_api_methods = True

repost_allowed_doctypes = [
	"Sales Invoice",
	"Purchase Invoice",
	"Journal Entry",
	"Payment Entry",
	"Purchase Receipt",
	"Expense Claim",
]


# Data Import
# -----------
# Import a Customer or Supplier with its contacts and addresses in one file.
data_import_providers = {
	"Customer": "erpnext.utilities.party_import_provider.PartyImportProvider",
	"Supplier": "erpnext.utilities.party_import_provider.PartyImportProvider",
}

# Expose method source code through the API discovery endpoints. Safe for open
# source apps and helps API clients understand what a method does.
expose_discovery_source = True

audit_trail_doctypes = [
	"Expense Claim",
	"Payroll Entry",
	"Salary Slip",
	"Leave Encashment",
	"Gratuity",
]

employee_holiday_list = ["erpnext.hr_core.utils.holiday_list.get_holiday_list_for_employee"]
