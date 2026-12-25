import { createResource } from "frappe-ui"

export const settings = createResource({
	url: "erpnext.hr_core.api.get_hr_settings",
	auto: true,
})