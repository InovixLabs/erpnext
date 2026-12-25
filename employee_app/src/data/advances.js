import { createResource } from "frappe-ui"

const transformAdvanceData = (data) => {
	return data.map((claim) => {
		claim.doctype = "Employee Advance"
		return claim
	})
}

export const advanceBalance = createResource({
	url: "erpnext.hr_core.api.get_employee_advance_balance",
	auto: true,
	cache: "hr:employee_advance_balance",
	transform(data) {
		return transformAdvanceData(data)
	},
})
