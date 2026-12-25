import router from "@/router"
import { createResource } from "frappe-ui"

export const userResource = createResource({
	url: "erpnext.hr_core.api.get_current_user_info",
	cache: "hr:user",
	onError(error) {
		if (error && error.exc_type === "AuthenticationError") {
			router.push({ name: "Login" })
		}
	},
})
