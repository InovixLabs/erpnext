import frappe
from frappe import _
from frappe.utils import flt, getdate


def get_setup_stages(wizard_args=None):
	stages = [
		{
			"status": _("Creating your holiday list"),
			"fail_msg": _("Failed to create your holiday list"),
			"tasks": [
				{
					"fn": create_default_holiday_list,
					"args": holiday_list_from_wizard_args(wizard_args) if wizard_args else None,
					"fail_msg": _("Failed to create your holiday list"),
				}
			],
		},
		{
			"status": _("Setting your working hours"),
			"fail_msg": _("Failed to set your working hours"),
			"tasks": [
				{
					"fn": set_standard_working_hours,
					"args": wizard_args,
					"fail_msg": _("Failed to set your working hours"),
				}
			],
		},
	]

	return stages


def set_standard_working_hours(wizard_args: dict | None):
	hours = flt((wizard_args or {}).get("standard_working_hours"))
	if hours > 0:
		frappe.db.set_single_value("HR Settings", "standard_working_hours", hours)


WEEKLY_OFFS_BY_COUNTRY = {
	"AE": ("Saturday", "Sunday"),
	"BD": ("Friday",),
	"BH": ("Friday", "Saturday"),
	"EG": ("Friday", "Saturday"),
	"IL": ("Friday", "Saturday"),
	"IR": ("Friday",),
	"JO": ("Friday", "Saturday"),
	"KW": ("Friday", "Saturday"),
	"OM": ("Friday", "Saturday"),
	"QA": ("Friday", "Saturday"),
	"SA": ("Friday", "Saturday"),
}


def holiday_list_from_wizard_args(wizard_args: dict) -> dict:
	"""Narrow the raw wizard payload to the fields the default holiday list needs."""
	return {
		"company": wizard_args.get("company_name"),
		"country": wizard_args.get("country"),
		"from_date": wizard_args.get("fy_start_date"),
		"to_date": wizard_args.get("fy_end_date"),
	}


def create_default_holiday_list(details: dict | None):
	"""Create the company's default holiday list for its first fiscal year, never failing the setup."""
	company = details.get("company") if details else None
	if not company or not frappe.db.exists("Company", company):
		return

	if frappe.db.get_value("Company", company, "default_holiday_list"):
		return

	frappe.db.savepoint("default_holiday_list")
	try:
		holiday_list = make_holiday_list(
			company, details.get("country"), details.get("from_date"), details.get("to_date")
		)
		frappe.db.set_value("Company", company, "default_holiday_list", holiday_list.name)
	except Exception:
		frappe.db.rollback(save_point="default_holiday_list")
		frappe.log_error(title="Failed to create the default holiday list")


def make_holiday_list(company: str, country: str | None, from_date: str | None, to_date: str | None):
	from_date = getdate(from_date or f"{getdate().year}-01-01")
	to_date = getdate(to_date or f"{from_date.year}-12-31")
	year = str(from_date.year) if from_date.year == to_date.year else f"{from_date.year}-{to_date.year}"
	name = f"{company} {year}"

	if frappe.db.exists("Holiday List", name):
		return frappe.get_doc("Holiday List", name)

	holiday_list = frappe.new_doc("Holiday List")
	holiday_list.holiday_list_name = name
	holiday_list.from_date = from_date
	holiday_list.to_date = to_date

	country_code = get_country_code(country)
	if is_supported_by_holidays_library(country_code):
		holiday_list.country = country_code
		holiday_list.get_local_holidays()

	# after public holidays, so a holiday on a weekend keeps its name instead of the weekday's
	for weekly_off in WEEKLY_OFFS_BY_COUNTRY.get(country_code, ("Sunday",)):
		holiday_list.weekly_off = weekly_off
		holiday_list.get_weekly_off_dates()

	holiday_list.insert()
	return holiday_list


def get_country_code(country: str | None) -> str | None:
	if not country:
		return None

	code = frappe.db.get_value("Country", country, "code")
	return code.upper() if code else None


def is_supported_by_holidays_library(country_code: str | None) -> bool:
	from holidays.utils import list_supported_countries

	return bool(country_code) and country_code in list_supported_countries()
