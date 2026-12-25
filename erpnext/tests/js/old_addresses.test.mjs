import assert from "node:assert/strict";
import { describe, it } from "node:test";

import { keep_old_addresses } from "../../public/js/utils/old_addresses.js";

function fake_desk() {
  return {
    re_route: {},
    router: {
      setup_shell_routes() {
        this.module_slugs = new Set(["selling"]);
      },
    },
  };
}

describe("Old menu addresses", () => {
  it("sends a renamed page to its new address", () => {
    const frappe = fake_desk();
    keep_old_addresses(frappe);
    assert.equal(frappe.re_route.selling, "sales");
    assert.equal(frappe.re_route["hr-setup"], "employees");
    assert.equal(frappe.re_route.accounting, "accounts");
  });

  it("keeps reading an old section name in front of a document", () => {
    const frappe = fake_desk();
    keep_old_addresses(frappe);
    frappe.router.setup_shell_routes();
    assert.deepEqual([...frappe.router.module_slugs].sort(), [
      "quality",
      "selling",
    ]);
  });
});
