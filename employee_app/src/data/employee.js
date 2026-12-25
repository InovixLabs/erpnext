import router from "@/router"
import { createResource } from "frappe-ui"

export const employeeResource = createResource({
	url: "erpnext.hr_core.api.get_current_employee_info",
	cache: "hr:employee",
	onError(error) {
		if (error && error.exc_type === "AuthenticationError") {
			router.push("/login")
		}
	},
})
