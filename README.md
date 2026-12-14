# Odoo 19 — Car Dealership & Rental ERP

A custom Odoo 19 Fleet and Sales application featuring vehicle cost tracking, dealership vehicle sales, mileage-based rental pricing, and automated excess-distance billing.

See [custom_addons/car_dealership_rental/WALKTHROUGH.md](custom_addons/car_dealership_rental/WALKTHROUGH.md) for the full architecture and learning walkthrough.

## Features

- **Fleet Dealership & Rental Management** — Classify vehicles for Sale, Rent, or Both with live availability tracking (`Available`, `Reserved`, `Rented`, `In Maintenance`, `Sold`).
- **Vehicle Cost Tracking & Profitability** — Dedicated cost ledger (`car.vehicle.cost`) aggregated with purchase value, Fleet services, and Fleet contracts to compute Total Cost, Cost per Distance Unit, and Net Profit.
- **Mileage-Based Rental Pricing** — Configurable daily rate, included daily distance allowance, and excess-distance rate per vehicle/rental.
- **Automated Excess-Distance Billing** — Return Wizard logs return odometer readings into `fleet.vehicle.odometer`, calculates excess distance live, appends excess-distance lines to the linked `sale.order`, and generates draft customer invoices (`account.move`).

## Local Setup (Using Shared `odoo19-core`)

This repository is designed to run against a shared local Odoo 19 runtime at `D:\MyProjects\odoo19-core`.

1. Copy `config/odoo.conf.example` to `config/odoo.conf` and adjust your PostgreSQL credentials / paths if needed.
2. Start Odoo 19 in developer reload mode:
   ```powershell
   .\run.ps1
   ```
3. Open `http://localhost:8069` and install **Car Dealership & Rental ERP**.

## Running Automated Tests

```powershell
.\test.ps1
```
