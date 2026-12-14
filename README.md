# Odoo 19 — Car Dealership & Rental ERP

A custom Odoo 19 Fleet and Sales application featuring dealership vehicle sales, vehicle cost tracking and profitability analytics, mileage-based rental pricing, and automated excess-distance billing.

See [custom_addons/car_dealership_rental/WALKTHROUGH.md](custom_addons/car_dealership_rental/WALKTHROUGH.md) for the full architecture and learning walkthrough.

## Key Features

- **Fleet Dealership & Rental Management** — Classify vehicles for **Sale**, **Rent**, or **Sale & Rent** with live availability tracking (`Available`, `Reserved`, `Rented`, `In Maintenance`, `Sold`) and one-click dealership vehicle quotations.
- **Vehicle Cost Tracking & Profitability** — Dedicated cost ledger (`car.vehicle.cost`) aggregated with purchase value, Fleet services, and Fleet contracts to compute **Total Vehicle Cost**, **Cost per Distance Unit**, **Rental & Sale Revenue**, and **Net Profit / Loss**.
- **Mileage-Based Rental Pricing** — Configurable daily rate, included daily distance allowance, excess-distance rate, and security deposit per vehicle and rental order.
- **Automated Excess-Distance Billing** — Return Wizard previews distance driven and excess fees live, logs return odometer readings into `fleet.vehicle.odometer`, appends excess-distance and extra-charge lines to the linked `sale.order`, and automatically generates draft customer invoices (`account.move`).

## Screenshots

### Rental Orders — List & Kanban Views
Track all rentals across `Draft`, `Reserved`, `Checked Out`, `Returned`, and `Invoiced` stages with distance driven, excess distance, excess fees, and totals.

![Rental Orders List View](docs/screenshots/01_rental_orders_list.png)

![Rental Orders Kanban View](docs/screenshots/02_rental_orders_kanban.png)

### Automated Excess-Distance Billing & Return Wizard
Completed rentals display full pickup/return odometer logs, mileage allowances, excess-distance fees, linked Sales Orders, customer invoices, and chatter audit trails.

![Invoiced Rental Order with Excess Distance](docs/screenshots/03_rental_order_invoiced_excess.png)

When checking in a vehicle, the **Return Vehicle & Automated Excess Billing** wizard calculates distance driven, excess distance, and excess fees in real time before confirming return and generating the invoice.

![Return Vehicle & Excess-Distance Billing Wizard](docs/screenshots/04_return_wizard_preview.png)

### Fleet Inventory & Vehicle Profitability Analytics
Monitor vehicle usage type, live availability badges, cumulative vehicle costs, and per-vehicle net profit across both rental and dealership inventory.

![Fleet Inventory List View](docs/screenshots/05_fleet_inventory_list.png)

Each vehicle form includes a **Dealership & Rental** tab breaking down acquisition cost, services, contracts, custom cost ledger entries, cost per distance unit, rental/excess/sale revenues, and net profit/loss, plus quick smart buttons for Rentals, Cost Ledger, and Sales.

![Vehicle Dealership & Rental Profitability Tab](docs/screenshots/06_vehicle_profitability_form.png)

### Vehicle Cost Ledger & Sales Orders
Log categorized vehicle expenses (`Acquisition / Prep`, `Maintenance & Repair`, `Fuel / Charging`, `Insurance`, `Detailing & Cleaning`, `Registration & Tax`, `Rental Damage Repair`) tied to vendors, odometer readings, and optional rentals.

![Vehicle Cost Ledger](docs/screenshots/07_vehicle_costs_ledger.png)

All rental orders and dealership vehicle sales seamlessly flow into Odoo Sales & Invoicing.

![Dealership & Rental Sales Orders](docs/screenshots/08_sales_orders.png)

## Local Setup

1. Copy `config/odoo.conf.example` to `config/odoo.conf` and configure your PostgreSQL credentials and Odoo `addons_path`.
2. Initialize the demo database and seed sample data (8 vehicles, 8 rental orders across all stages, 1 dealership vehicle sale, and 19 cost ledger entries):
   ```powershell
   .\seed.ps1
   ```
   *(Optional: pass `-Database my_db_name` to seed a custom database name; defaults to `odoo19_cdr_demo`.)*
3. Start Odoo 19 in developer reload mode:
   ```powershell
   .\run.ps1
   ```
4. Open `http://localhost:8069`, select `odoo19_cdr_demo`, sign in (`admin` / `admin`), and open **Car Dealership & Rental** from the app menu.

## Running Automated Tests

```powershell
.\test.ps1
```
