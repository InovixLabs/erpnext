<div align="center">
	<img src="./erpnext/public/images/clicknbalance-logo.svg" alt="ClickNBalance" height="60px"/>
	<p>Accounting, stock, selling, buying, manufacturing and projects in one place.</p>
</div>

## ClickNBalance

ClickNBalance is an ERP system to help you run your business: invoices, payments, stock, orders, production and projects,
all on one set of books.

### Key Features

- **Accounting**: Record transactions, manage cash flow, reconcile your bank and produce financial reports.
- **Order Management**: Track inventory, replenish stock, and manage sales orders, customers, suppliers and deliveries.
- **Manufacturing**: Bills of materials, work orders, material consumption, capacity planning and subcontracting.
- **Asset Management**: Fixed assets from purchase to disposal, with depreciation and maintenance.
- **Projects**: Tasks, timesheets, budgets and profitability per project.

### Under the Hood

ClickNBalance is an app for the [Frappe Framework](https://github.com/frappe/frappe), a full-stack Python and JavaScript
web framework. The Python package and app are named `erpnext`; that name is internal and never shown to users.

## Development Setup

1. Set up a Frappe bench by following the [installation steps](https://github.com/frappe/bench) and start it:
   ```sh
   bench start
   ```

2. In another terminal, create a site, add this app and install it:
   ```sh
   bench new-site clicknbalance.localhost
   bench get-app <path or git URL of this repository>
   bench --site clicknbalance.localhost install-app erpnext
   ```

3. Open `http://clicknbalance.localhost:8000/desk` in your browser.

After pulling changes that touch DocType JSON, patches or hooks, run `bench --site <site> migrate`, and
`bench build --app erpnext` after front-end changes.

## License

ClickNBalance is free software, licensed under the GNU General Public License v3. See [license.txt](license.txt).
It is based on ERPNext, copyright Frappe Technologies Pvt. Ltd. and contributors, which is published under the same
license.
