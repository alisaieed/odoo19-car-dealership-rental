# Car Dealership & Rental ERP — Odoo 19 Learning Walkthrough

This guide walks through the design, architecture, Odoo 19 patterns, and implementation details of the `car_dealership_rental` custom module. Use it as a hands-on study reference while exploring the codebase.

---

## 1. Business Goal & System Architecture

The module extends Odoo's **Fleet** (`fleet`) and **Sales** (`sale_management`) apps into a unified **Car Dealership & Rental ERP** with four core capabilities:

1. **Fleet Classification & Availability** — Manage vehicles for Dealership Sale, Rental, or Both, tracking live status (`Available` → `Reserved` → `Rented` → `Sold`).
2. **Vehicle Cost Tracking & Profitability** — Aggregate purchase value, Fleet service logs, Fleet contracts, and custom operational expenses (`car.vehicle.cost`) against rental and sale revenues to compute **Net Profit** and **Cost per Distance Unit**.
3. **Mileage-Based Rental Pricing** — Configure daily rates, included daily distance allowances (e.g., 200 km/day), and excess-distance rates per vehicle, with per-rental overrides.
4. **Automated Excess-Distance Billing** — Capture pickup and return odometers, log them into `fleet.vehicle.odometer`, calculate excess distance automatically via a Return Wizard, append excess-distance lines to the linked `sale.order`, and generate a draft customer invoice (`account.move`).

### Model Relationship Diagram

```mermaid
flowchart LR
    FV["fleet.vehicle\n(Extended)"]
    CVC["car.vehicle.cost\n(Cost Ledger)"]
    FVO["fleet.vehicle.odometer\n(Odometer Logs)"]
    CRO["car.rental.order\n(Rental Lifecycle)"]
    WIZ["car.rental.return.wizard\n(Transient Return Popup)"]
    SO["sale.order & lines\n(Extended)"]
    INV["account.move\n(Customer Invoice)"]

    FV -->|"1 : N custom_cost_ids"| CVC
    FV -->|"1 : N rental_order_ids"| CRO
    CRO -->|"logs pickup & return"| FVO
    CRO -->|"opens at return"| WIZ
    WIZ -->|"completes return & triggers billing"| CRO
    CRO -->|"creates & appends excess line"| SO
    FV -->|"direct dealership sale"| SO
    SO -->|"_create_invoices()"| INV
```

---

## 2. Module Anatomy (File-by-File)

```text
custom_addons/car_dealership_rental/
├── __init__.py                         # Imports models & wizard packages
├── __manifest__.py                     # Module metadata, dependencies, load order
├── data/
│   ├── ir_sequence_data.xml            # Auto-numbering sequence: RNT/YYYY/00001
│   └── product_data.xml                # Pre-configured service products for billing
├── models/
│   ├── __init__.py
│   ├── fleet_vehicle.py                # Extends fleet.vehicle (pricing, costs, profit)
│   ├── car_vehicle_cost.py             # New model: operational vehicle cost ledger
│   ├── car_rental_order.py             # New model: rental lifecycle & billing engine
│   └── sale_order.py                   # Extends sale.order & sale.order.line
├── security/
│   ├── car_dealership_security.xml     # User/Manager groups & multi-company rules
│   └── ir.model.access.csv             # Model-level CRUD permissions
├── views/
│   ├── fleet_vehicle_views.xml         # Adds Dealership & Rental tab + smart buttons
│   ├── car_vehicle_cost_views.xml      # List, Form, Pivot, Graph, Search views
│   ├── car_rental_order_views.xml      # List, Kanban, Form, Calendar, Pivot, Graph
│   ├── sale_order_views.xml            # Links Sales Orders to Rental / Vehicle
│   └── menus.xml                       # Top-level App menu & submenus
├── wizard/
│   ├── __init__.py
│   ├── car_rental_return_wizard.py     # TransientModel for check-in & live preview
│   └── car_rental_return_wizard_views.xml
└── tests/
    ├── __init__.py
    └── test_car_dealership_rental.py   # Automated TransactionCase test suite
```

> **Learning Tip — Manifest Load Order (`data` list in `__manifest__.py`):**
> Odoo loads XML/CSV files sequentially. Always put **security groups** before **ir.model.access.csv**, **data/sequences** before **views**, and **actions/wizards** before **menus** that reference them.

---

## 3. Core Odoo 19 Concepts Demonstrated

### A. Three Types of Models
1. **Classical Inheritance (`_inherit`)** — `models/fleet_vehicle.py` and `models/sale_order.py` add fields and override methods directly on core Odoo models without creating new database tables.
   - Example: `SaleOrder.action_confirm()` calls `super().action_confirm()` and then marks `dealership_vehicle_id.availability_status = 'sold'`.
2. **New Persistent Models (`_name`)** — `car.rental.order` and `car.vehicle.cost` create new PostgreSQL tables and mix in `['mail.thread', 'mail.activity.mixin']` for chatter logging and scheduled activities.
3. **Transient Models (`models.TransientModel`)** — `car.rental.return.wizard` stores temporary popup data that Odoo periodically vacuum-cleans, ideal for multi-field confirmation dialogs with live previews.

### B. Stored Computed Fields & Cross-Model Aggregation
In `models/fleet_vehicle.py`, `_compute_financial_metrics()` uses `@api.depends(...)` across **four related models**:
- `log_services.amount` & `log_services.state`
- `log_contracts.amount` & `log_contracts.state`
- `custom_cost_ids.amount` & `custom_cost_ids.state`
- `rental_order_ids.total_amount`, `rental_order_ids.excess_distance_amount`, `rental_order_ids.state`
- `dealership_sale_order_ids.amount_untaxed`, `dealership_sale_order_ids.state`

Setting `store=True` persists these totals in the database so they can be **sorted, grouped, summed in List views, and analyzed in Pivot/Graph views**. Meanwhile, `cost_per_distance` is left non-stored because `fleet.vehicle.odometer` is itself a non-stored computed field on `fleet.vehicle`.

### C. Business Logic Validation (`@api.constrains` & Overlap Guard)
In `models/car_rental_order.py`:
- `@api.constrains('pickup_date', 'return_date')` blocks inverted date ranges.
- `@api.constrains('pickup_odometer', 'return_odometer')` prevents odometer rollback.
- `_check_vehicle_overlap()` searches for any confirmed/ongoing rental on the same vehicle where:
  ```python
  ('pickup_date', '<', order.return_date),
  ('return_date', '>', order.pickup_date),
  ```
  This classic interval-overlap check guarantees a car cannot be double-booked.

### D. Programmatic Sales Order & Automated Invoicing
When a rental is confirmed (`action_confirm`), the module creates a `sale.order` using Odoo's `Command.create(...)` helper and confirms it immediately.

When the car is returned (`_complete_return` → `_sync_sale_order_and_bill_excess`):
1. A new `fleet.vehicle.odometer` record is created with `return_odometer`.
2. If actual rental days grew beyond the planned duration, the base rental line's `product_uom_qty` is updated.
3. If `excess_distance > 0` and `not excess_billed`:
   - A new `sale.order.line` is appended to the confirmed `sale.order` with `is_excess_distance_line = True`, quantity = `excess_distance`, and `price_unit = excess_distance_rate`.
   - `excess_billed = True` acts as an idempotency guard so excess distance is never billed twice.
4. Because our service products use `invoice_policy = 'order'`, the newly appended lines are immediately invoiceable, allowing `sale_order._create_invoices()` to generate the customer invoice automatically.

---

## 4. Odoo 19 Specifics & Lessons Learned

If you have seen tutorials for Odoo 15–17, notice these important **Odoo 19** updates used in this module:

| Area | Older Odoo (15–17) | Odoo 19 (Used Here) |
| :--- | :--- | :--- |
| List views | `<tree>` | `<list>` |
| Chatter in forms | `<div class="oe_chatter">...</div>` | `<chatter/>` |
| Kanban templates | `<t t-name="kanban-box">` | `<t t-name="card">` |
| Conditional visibility | `attrs="{'invisible': [...]}"` | `invisible="state != 'draft'"` |
| Security groups | `category_id` + `users` on `res.groups` | `res.groups.privilege` + `privilege_id` + `user_ids` |
| Product type | `detailed_type = 'service'` | `type = 'service'` |
| Draft invoice names | Often assumed string | Draft `account.move.name` can be `False`; always use `inv.display_name` (caught by our automated test!) |

---

## 5. Hands-On Walkthrough (Try It in the UI)

Start Odoo 19 locally:
```powershell
.\.venv\Scripts\python.exe odoo\odoo-bin -c config\odoo.conf --dev=reload,xml
```

Then follow this end-to-end scenario at `http://localhost:8069`:

1. **Configure a Vehicle**
   - Open **Car Dealership & Rental → Fleet Inventory** and create (or open) a vehicle.
   - Set **Purchase Value** (Tax Info tab) to `20,000` and **Last Odometer** to `10,000 km`.
   - Open the **Dealership & Rental** tab:
     - Business Usage: `Sale & Rent`
     - Daily Rental Rate: `60.00`, Included Distance / Day: `200 km`, Excess Distance Rate: `0.50`
     - Dealership Sale Price: `28,500.00`
2. **Track Vehicle Costs**
   - Click the **Cost Ledger** smart button (or **Vehicle Costs** menu) and add a confirmed entry (e.g., *Full Detailing*, `150.00`).
   - Return to the vehicle's **Dealership & Rental** tab and observe **Total Vehicle Cost** and **Cost per Distance Unit** update automatically.
3. **Run a Mileage-Based Rental with Excess Distance**
   - Open **Rental Orders → New**, pick a Customer and your Vehicle, and set a **3-day** period (`600 km` included).
   - Click **Confirm Reservation** → check the **Sales Order** smart button (base line: `3 × 60.00 = 180.00`).
   - Click **Check Out Vehicle** → vehicle status becomes `Rented` and a pickup odometer log is recorded.
   - Click **Return Vehicle & Bill Excess**:
     - Enter Return Odometer: `10,850` (`850 km` driven → `250 km` excess → `125.00` fee previewed live).
     - Add Extra Charges: `40.00` (*Fuel refill*), keep **Auto-Create Customer Invoice** checked, and click **Confirm Return & Bill**.
   - Inspect the **Sales Order** (3 lines: Base Rental, Excess Distance Charge, Extra Charges) and the generated **Customer Invoice** (`345.00` untaxed).
   - Check the Vehicle form: status is back to `Available`, and **Total Rental Revenue** (`345.00`) and **Excess-Distance Revenue** (`125.00`) are updated.
4. **Sell a Vehicle (Dealership Flow)**
   - On the Vehicle form, click **Sell Vehicle** in the header, choose a customer, and confirm the Sales Order.
   - The vehicle automatically transitions to `Sold` and updates **Dealership Sale Revenue** and **Net Profit / Loss**.

---

## 6. Automated Testing

The test suite in `tests/test_car_dealership_rental.py` uses `TransactionCase` (each test runs inside a rolled-back database transaction) with `@tagged('post_install', '-at_install')`.

Run the tests from PowerShell:
```powershell
.\.venv\Scripts\python.exe odoo\odoo-bin -c config\odoo.conf -d odoo19_test_cdr -u car_dealership_rental --stop-after-init --test-tags /car_dealership_rental --log-level=test
```

What the 4 test cases verify:
- `test_01_vehicle_cost_tracking_and_profitability` — aggregates purchase value, Fleet service logs, and confirmed cost ledger entries (while ignoring cancelled costs).
- `test_02_mileage_rental_and_automated_excess_billing` — tests the full reservation → checkout → return wizard → excess SO line → automated invoice pipeline.
- `test_03_overlap_and_odometer_constraints` — ensures double-booking and backward odometer readings raise `ValidationError`.
- `test_04_dealership_vehicle_sale` — ensures confirming a dealership Sales Order marks the vehicle `sold` and computes net profit.

---

## 7. Next Learning Exercises (Ideas to Extend This Module)

Want to push your Odoo 19 skills further? Try adding:
1. **QWeb PDF Report** — A printable *Rental Agreement & Return Receipt* showing pickup/return odometers, allowance, and excess fee breakdown.
2. **Scheduled Action (`ir.cron`)** — Automatically flag overdue rentals (`state == 'ongoing'` and `return_date < now`) and create a follow-up activity for the salesperson.
3. **Demo Data (`data/demo_data.xml`)** — Sample vehicles, cost entries, and rentals loaded only when demo data is enabled.
4. **Portal View** — Allow customers to view their rental agreements and mileage summaries in the Odoo Customer Portal.
