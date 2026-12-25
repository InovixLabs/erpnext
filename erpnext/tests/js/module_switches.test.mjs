import assert from "node:assert/strict";
import { describe, it } from "node:test";

import { hide_switched_off } from "../../public/js/utils/module_switches.js";

const sidebars = () => ({
  Sales: { items: [{ key: "quote" }, { key: "lead" }, { key: "lead", added: 1 }] },
  Stock: { items: [{ key: "lead" }] },
});

function fake_desk(switched_off) {
  const frappe = {
    boot: {
      switched_off,
      module_sidebars: sidebars(),
      user: { can_read: ["Lead", "Item"], can_create: ["Lead"], can_search: ["Lead", "Item"] },
      allowed_reports: { "Lead Details": {}, "Stock Balance": {} },
      page_info: { "sales-funnel": {} },
      dashboards: [{ name: "CRM" }, { name: "Stock" }],
    },
    workspaces: { crm: { name: "CRM" }, stock: { name: "Stock" } },
    search: { utils: {} },
    re_route: { selling: "sales", leads: "crm" },
  };
  const { utils } = frappe.search;
  for (const name of ["search_in_list", "creatables", "doctype_layouts", "pages"])
    utils[`get_${name}`] = () => [];
  utils.get_doctypes = () => frappe.boot.user.can_read;
  utils.get_reports = () => Object.keys(frappe.boot.allowed_reports);
  utils.get_dashboards = () => frappe.boot.dashboards.map((row) => row.name);
  utils.get_workspaces = () => Object.keys(frappe.workspaces);
  return frappe;
}

const off = {
  rows: { Sales: ["lead"], Gone: ["x"] },
  screens: { DocType: ["Lead"], Report: ["Lead Details"], Dashboard: ["CRM"], Workspace: ["CRM"] },
};

describe("Module switches", () => {
  it("changes nothing when every module is on", () => {
    const frappe = fake_desk();
    hide_switched_off(frappe);
    assert.deepEqual(frappe.boot.module_sidebars, sidebars());
    assert.deepEqual(frappe.search.utils.get_doctypes(), ["Lead", "Item"]);
  });

  it("takes the entries out, also after the menu was rearranged", () => {
    const frappe = fake_desk(off);
    hide_switched_off(frappe);
    const expected = [{ key: "quote" }, { key: "lead", added: 1 }];
    assert.deepEqual(frappe.boot.module_sidebars.Sales.items, expected);
    assert.equal(frappe.boot.module_sidebars.Stock.items.length, 1);
    frappe.boot.module_sidebars = sidebars();
    assert.deepEqual(frappe.boot.module_sidebars.Sales.items, expected);
  });

  it("hides the screens from the search only", () => {
    const frappe = fake_desk(off);
    hide_switched_off(frappe);
    const { utils } = frappe.search;
    assert.deepEqual(utils.get_doctypes(), ["Item"]);
    assert.deepEqual(utils.get_reports(), ["Stock Balance"]);
    assert.deepEqual(utils.get_dashboards(), ["Stock"]);
    assert.deepEqual(utils.get_workspaces(), ["stock"]);
    assert.deepEqual(frappe.boot.user.can_read, ["Lead", "Item"]);
    assert.deepEqual(Object.keys(frappe.workspaces), ["crm", "stock"]);
  });

  it("sends bookmarks of a hidden page to Home", () => {
    const frappe = fake_desk(off);
    hide_switched_off(frappe);
    assert.equal(frappe.re_route.crm, "home");
    assert.equal(frappe.re_route["sales/crm"], "home");
    assert.equal(frappe.re_route.leads, "home");
    assert.equal(frappe.re_route.selling, "sales");
  });

  it("puts the lists back when a search fails", () => {
    const frappe = fake_desk(off);
    frappe.search.utils.get_pages = () => {
      throw new Error("no");
    };
    hide_switched_off(frappe);
    assert.throws(() => frappe.search.utils.get_pages());
    assert.deepEqual(frappe.boot.user.can_read, ["Lead", "Item"]);
  });
});
