# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

This is ClickNBalance, a rebrand of ERPNext: user-facing text says ClickNBalance, while the app, package and module paths stay `erpnext`. It is a Frappe Framework app (Python ≥3.14 backend, Frappe desk JS frontend), targeting `frappe>=17.0.0-dev,<18`. It does not run standalone: it lives at `apps/erpnext` inside a Frappe **bench** and every command below runs from the bench root against a site.

## Commands

```sh
# Tests (need a site with erpnext installed and `allow_tests` enabled)
bench --site <site> run-tests --app erpnext                                   # everything (slow)
bench --site <site> run-tests --module erpnext.stock.doctype.stock_entry.test_stock_entry
bench --site <site> run-tests --module erpnext.stock.doctype.stock_entry.test_stock_entry --test test_fifo
bench --site <site> run-tests --doctype "Stock Entry"
bench --site <site> run-tests --lightmode --module erpnext.tests.bootstrap_test_data   # seed shared test fixtures (CI does this first)

# JS unit tests (plain node:test, no bench needed)
yarn test:js

# Lint/format: pre-commit runs ruff (isort + lint + format), prettier, eslint, and a Postgres-compat check
pre-commit run --all-files
python .github/helper/postgres_compat.py <files>   # flags MySQL-only SQL; patches/ excluded

# After changing DocType JSON, patches, or hooks
bench --site <site> migrate
bench build --app erpnext
```

Frontend sub-projects (installed via root `yarn` postinstall):
- `banking/` — React 19 + Vite SPA for bank reconciliation; `yarn dev` (root) runs its dev server, build outputs to `erpnext/public/banking` and copies the entry to `erpnext/www/banking.html`.
- `islands/` — Vue components mounted into desk pages (`project_costing`, `project_overview`), built via `@framework/ui/vite/island` from frappe's `ui` package (`link:../../frappe/ui`, so frappe must sit beside erpnext in `apps/`).

## Style

- Python: tabs, double quotes, line length 110 (ruff config in `pyproject.toml`). Many lint rules are intentionally ignored there — don't "fix" them.
- Commits/PR titles follow conventional commits (`feat|fix|refactor|test|perf|chore|...`, lowercase type), enforced by commitlint.
- `develop` is the main branch; pre-commit blocks commits directly to it.
- SQL must work on both MariaDB and Postgres. Prefer `frappe.qb` / `frappe.db.get_*` over raw SQL. The Postgres CI job only runs when a PR has the `postgres` label.

## Architecture

### Modules and DocTypes
`erpnext/modules.txt` lists modules (Accounts, Stock, Selling, Buying, Manufacturing, Projects, Assets, Subcontracting, Regional, …). Each `erpnext/<module>/doctype/<name>/` holds the DocType definition (`<name>.json` — schema is data, edited in the JSON), its Python controller (`<name>.py`), desk form script (`<name>.js`), list view (`<name>_list.js`) and `test_<name>.py`. Reports live in `<module>/report/<name>/` (`.json` + `.py` with `execute(filters)` + `.js` filters).

### Transaction controller hierarchy
Most business logic for transactions is in shared base classes in `erpnext/controllers/`, not in individual DocTypes:

```
Document → StatusUpdater (status_updater.py: updates qty/% billed/delivered on linked docs)
  → TransactionBase (utilities/transaction_base.py)
    → AccountsController (taxes, currency, payment schedule, party validation, GL via make_gl_entries)
      → StockController (SLE creation, stock GL entries, reposting, serial/batch)
        → SellingController  → Sales Order / Delivery Note / Sales Invoice / Quotation
        → SubcontractingController → BuyingController → Purchase Order / Purchase Receipt / Purchase Invoice
```

`taxes_and_totals.py` computes all item/tax/grand totals and has a JS twin in `erpnext/public/js/controllers/taxes_and_totals.js`; `transaction.js`, `buying.js`, `accounts.js`, `stock_controller.js` there are the client-side counterparts of the Python controllers. Changes to calculation logic usually must be made on both sides.

Document mapping between transactions (e.g. Sales Order → Delivery Note) goes through `controllers/mapper.py` / `frappe.model.mapper.get_mapped_doc`; returns/credit notes via `controllers/sales_and_purchase_return.py`. Link-field search queries are in `controllers/queries.py`.

### Ledgers
- **General Ledger**: `erpnext/accounts/general_ledger.py::make_gl_entries` merges, rounds and posts GL Entries, plus Payment Ledger Entries for receivable/payable rows. Each submittable doc builds its entries in `get_gl_entries()`.
- **Stock Ledger**: `erpnext/stock/stock_ledger.py::make_sl_entries` creates Stock Ledger Entries; `update_entries_after` / `repost_future_sle` recompute valuation for back-dated entries. Back-dated or cancelled stock transactions enqueue a **Repost Item Valuation** doc that reposts SLEs and GLEs asynchronously.
- Serial/batch tracking goes through the **Serial and Batch Bundle** DocType rather than fields on item rows.

### hooks.py
`erpnext/hooks.py` wires much of the cross-cutting behaviour: `doc_events`, `scheduler_events`, `regional_overrides` (country-specific function overrides, implemented under `erpnext/regional/`), `accounting_dimension_doctypes`, `period_closing_doctypes`, desk JS bundles (`erpnext/public/js/*.bundle.js`). Check it before assuming a behaviour lives only in a DocType controller.

### Patches
Data migrations go in `erpnext/patches/v<major>_0/<name>.py` (with an `execute()` function) and must be registered in `erpnext/patches.txt` under `[pre_model_sync]` (runs before DocType JSON schema sync) or `[post_model_sync]` (after; the usual choice).

### Tests
Tests subclass `erpnext.tests.utils.ERPNextTestSuite` (a `unittest.TestCase`), which rolls back the DB and clears caches in `tearDown`; use `ERPNextTestSuite.change_settings(doctype, {...})` to temporarily alter single-DocType settings, and `set_user(...)` as a context manager. Shared fixtures (companies, items, warehouses, users, …) come from `BootStrapTestData` in the same file — run `erpnext.tests.bootstrap_test_data` once on a fresh test site. Factory helpers like `make_sales_invoice`, `make_purchase_receipt`, `make_stock_entry` live in the respective DocType test files / `stock/doctype/stock_entry/stock_entry_utils.py` and are imported across modules.
