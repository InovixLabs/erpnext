"""Shared code of the HR and Payroll modules: setup, overrides, API of the employee app, tests.

HR and Payroll were merged into this app from https://github.com/frappe/hrms (GPL v3), commit
cbc5ddd926730acf437363368f9387f03366f508. The copyright notices in the files are kept. See attributions.md."""

import frappe

HR_MODULES = (
	"HR Setup",
	"Tenure",
	"Recruitment",
	"Shift and Attendance",
	"Leaves",
	"Expenses",
	"Performance",
	"Payroll",
	"Tax and Benefits",
	"HR",
)


def refetch_resource(cache_key: str | list, user=None):
	frappe.publish_realtime(
		"hr:refetch_resource",
		{"cache_key": cache_key},
		user=user or frappe.session.user,
		after_commit=True,
	)
