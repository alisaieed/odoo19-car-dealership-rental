"""Seed realistic demo data for Car Dealership & Rental ERP.

Run via:
    .\\seed.ps1
or directly with Odoo shell:
    Get-Content scripts\\seed_demo_data.py | & "D:\\MyProjects\\odoo19-core\\.venv\\Scripts\\python.exe" "D:\\MyProjects\\odoo19-core\\odoo\\odoo-bin" shell -c config\\odoo.conf -d odoo19_cdr_demo --no-http
"""

from datetime import datetime, timedelta
from odoo import fields
from odoo.fields import Command


def seed_demo_data(env):
    Vehicle = env['fleet.vehicle']
    if Vehicle.search([('license_plate', '=', 'CDR-101')], limit=1):
        print('Demo data already seeded (found CDR-101). Skipping.')
        return

    print('Seeding Car Dealership & Rental ERP demo data...')

    # Ensure admin user has Car Dealership & Rental Manager group
    admin_user = env.ref('base.user_admin', raise_if_not_found=False)
    manager_group = env.ref('car_dealership_rental.group_car_rental_manager', raise_if_not_found=False)
    if admin_user and manager_group and manager_group not in admin_user.group_ids:
        admin_user.write({'group_ids': [Command.link(manager_group.id)]})

    # --- 1. Customers & Vendors ---
    Partner = env['res.partner']

    def get_or_create_partner(name, email, phone, is_company=False, city='Austin'):
        partner = Partner.search([('name', '=', name)], limit=1)
        if not partner:
            partner = Partner.create({
                'name': name,
                'email': email,
                'phone': phone,
                'is_company': is_company,
                'city': city,
            })
        return partner

    cust_sarah = get_or_create_partner('Sarah Jenkins', 'sarah.jenkins@example.com', '+1 512-555-0142', False, 'Austin')
    cust_marcus = get_or_create_partner('Marcus Vance', 'marcus.vance@example.com', '+1 512-555-0198', False, 'Dallas')
    cust_elena = get_or_create_partner('Elena Rostova', 'elena.rostova@example.com', '+1 512-555-0174', False, 'Houston')
    cust_david = get_or_create_partner('David Chen', 'david.chen@example.com', '+1 512-555-0133', False, 'San Antonio')
    cust_apex = get_or_create_partner('Apex Executive Travel', 'bookings@apexexec.example.com', '+1 512-555-0100', True, 'Austin')
    cust_horizon = get_or_create_partner('Horizon Media Group', 'fleet@horizonmedia.example.com', '+1 512-555-0166', True, 'Dallas')

    vendor_care = get_or_create_partner('Precision Auto Care', 'service@precisionauto.example.com', '+1 512-555-0211', True, 'Austin')
    vendor_detail = get_or_create_partner('Metro Detailing Studio', 'hello@metrodetail.example.com', '+1 512-555-0222', True, 'Austin')
    vendor_tires = get_or_create_partner('Citywide Tire & Brake', 'shop@citywidetire.example.com', '+1 512-555-0233', True, 'Austin')
    vendor_ins = get_or_create_partner('ShieldFleet Insurance', 'policies@shieldfleet.example.com', '+1 512-555-0244', True, 'Dallas')

    # --- 2. Brands & Vehicle Models ---
    Brand = env['fleet.vehicle.model.brand']
    Model = env['fleet.vehicle.model']

    def get_or_create_model(brand_name, model_name):
        brand = Brand.search([('name', '=', brand_name)], limit=1)
        if not brand:
            brand = Brand.create({'name': brand_name})
        model = Model.search([('name', '=', model_name), ('brand_id', '=', brand.id)], limit=1)
        if not model:
            model = Model.create({'name': model_name, 'brand_id': brand.id})
        return model

    m_bmw_330i = get_or_create_model('BMW', '330i xDrive')
    m_tesla_m3 = get_or_create_model('Tesla', 'Model 3 Long Range')
    m_toyota_rav4 = get_or_create_model('Toyota', 'RAV4 Prime')
    m_mb_c300 = get_or_create_model('Mercedes-Benz', 'C 300 4MATIC')
    m_bmw_x5 = get_or_create_model('BMW', 'X5 xDrive40i')
    m_toyota_camry = get_or_create_model('Toyota', 'Camry Hybrid')
    m_porsche_911 = get_or_create_model('Porsche', '911 Carrera')
    m_ford_mustang = get_or_create_model('Ford', 'Mustang GT')

    # --- 3. Fleet Vehicles ---
    def create_vehicle(model, plate, vin, usage, net_val, sale_price, daily_rate, inc_dist, excess_rate, deposit, odo, color='Silver'):
        v = Vehicle.create({
            'model_id': model.id,
            'license_plate': plate,
            'vin_sn': vin,
            'usage_type': usage,
            'availability_status': 'available',
            'net_car_value': net_val,
            'car_value': sale_price or net_val,
            'sale_price': sale_price,
            'daily_rate': daily_rate,
            'included_distance_per_day': inc_dist,
            'excess_distance_rate': excess_rate,
            'security_deposit': deposit,
            'odometer_unit': 'kilometers',
            'color': color,
            'model_year': '2025',
            'seats': 5,
            'doors': 4,
            'transmission': 'automatic',
        })
        env['fleet.vehicle.odometer'].create({
            'vehicle_id': v.id,
            'value': odo,
            'date': fields.Date.today() - timedelta(days=35),
        })
        return v

    v_bmw_330i = create_vehicle(m_bmw_330i, 'CDR-101', 'WBA5R7C50LFH10101', 'both', 36500.0, 44900.0, 95.0, 200.0, 0.45, 500.0, 14200.0, 'Mineral Grey')
    v_tesla_m3 = create_vehicle(m_tesla_m3, 'CDR-102', '5YJ3E1EB2PF202022', 'rental', 34000.0, 0.0, 89.0, 250.0, 0.35, 400.0, 18500.0, 'Pearl White')
    v_rav4 = create_vehicle(m_toyota_rav4, 'CDR-103', 'JTMEB3FV0PD303033', 'rental', 31000.0, 0.0, 75.0, 200.0, 0.30, 300.0, 22400.0, 'Blueprint Blue')
    v_c300 = create_vehicle(m_mb_c300, 'CDR-104', 'W1KWF8EB4PR404044', 'both', 39000.0, 47500.0, 110.0, 200.0, 0.50, 600.0, 11800.0, 'Obsidian Black')
    v_bmw_x5 = create_vehicle(m_bmw_x5, 'CDR-105', '5UXCR6C09P9505055', 'rental', 52000.0, 0.0, 145.0, 200.0, 0.60, 750.0, 9600.0, 'Alpine White')
    v_camry = create_vehicle(m_toyota_camry, 'CDR-106', '4T1B21HK1PU606066', 'rental', 24500.0, 0.0, 62.0, 220.0, 0.25, 250.0, 31200.0, 'Celestial Silver')
    v_porsche = create_vehicle(m_porsche_911, 'CDR-201', 'WP0AA2A95PS707077', 'dealership', 96000.0, 118500.0, 0.0, 0.0, 0.0, 0.0, 4150.0, 'Guards Red')
    v_mustang = create_vehicle(m_ford_mustang, 'CDR-202', '1FA6P8CF8P5808088', 'dealership', 37500.0, 46900.0, 0.0, 0.0, 0.0, 0.0, 6800.0, 'Shadow Black')

    # --- 4. Rental Orders (covering Invoiced with Excess, Returned, Ongoing/Checked Out, Reserved, Draft) ---
    Rental = env['car.rental.order']
    now = fields.Datetime.now()

    # 4a. Completed & Invoiced rental WITH excess distance & extra charge (BMW 330i)
    r1_pickup = now - timedelta(days=18)
    r1_return = now - timedelta(days=13)  # 5 days -> 1,000 km included
    r1 = Rental.create({
        'partner_id': cust_apex.id,
        'driver_license_no': 'TX-8841290',
        'vehicle_id': v_bmw_330i.id,
        'pickup_date': r1_pickup,
        'return_date': r1_return,
        'pickup_odometer': 14200.0,
        'notes': 'Executive airport transfer & regional client tour.',
    })
    r1.action_confirm()
    r1.action_checkout()
    # Driven 1,420 km -> 420 km excess @ $0.45/km = $189.00 + $45 fuel refill
    r1._complete_return(
        return_odometer=15620.0,
        actual_return_date=r1_return,
        extra_charges_amount=45.0,
        extra_charges_note='Fuel refill service (half tank)',
        auto_create_invoice=True,
    )

    # 4b. Second completed & invoiced rental on BMW 330i WITH excess distance
    r2_pickup = now - timedelta(days=10)
    r2_return = now - timedelta(days=7)  # 3 days -> 600 km included
    r2 = Rental.create({
        'partner_id': cust_sarah.id,
        'driver_license_no': 'TX-5520194',
        'vehicle_id': v_bmw_330i.id,
        'pickup_date': r2_pickup,
        'return_date': r2_return,
        'pickup_odometer': 15620.0,
        'notes': 'Weekend Hill Country getaway.',
    })
    r2.action_confirm()
    r2.action_checkout()
    # Driven 860 km -> 260 km excess @ $0.45/km = $117.00
    r2._complete_return(
        return_odometer=16480.0,
        actual_return_date=r2_return,
        extra_charges_amount=0.0,
        auto_create_invoice=True,
    )

    # 4c. Completed & Invoiced rental WITHIN allowance (Mercedes C 300)
    r3_pickup = now - timedelta(days=12)
    r3_return = now - timedelta(days=8)  # 4 days -> 800 km included
    r3 = Rental.create({
        'partner_id': cust_horizon.id,
        'driver_license_no': 'TX-7730412',
        'vehicle_id': v_c300.id,
        'pickup_date': r3_pickup,
        'return_date': r3_return,
        'pickup_odometer': 11800.0,
        'notes': 'Production crew executive sedan.',
    })
    r3.action_confirm()
    r3.action_checkout()
    # Driven 640 km -> within 800 km allowance (0 excess)
    r3._complete_return(
        return_odometer=12440.0,
        actual_return_date=r3_return,
        extra_charges_amount=0.0,
        auto_create_invoice=True,
    )

    # 4d. Returned (not yet invoiced) rental WITH excess distance (Toyota Camry before maintenance)
    r4_pickup = now - timedelta(days=7)
    r4_return = now - timedelta(days=3)  # 4 days -> 880 km included
    r4 = Rental.create({
        'partner_id': cust_david.id,
        'driver_license_no': 'TX-3194821',
        'vehicle_id': v_camry.id,
        'pickup_date': r4_pickup,
        'return_date': r4_return,
        'pickup_odometer': 31200.0,
        'notes': 'Inter-city business commute.',
    })
    r4.action_confirm()
    r4.action_checkout()
    # Driven 1,080 km -> 200 km excess @ $0.25/km = $50.00
    r4._complete_return(
        return_odometer=32280.0,
        actual_return_date=r4_return,
        extra_charges_amount=35.0,
        extra_charges_note='Interior express detailing',
        auto_create_invoice=False,
    )
    # Put Camry in maintenance for scheduled brake service
    v_camry.availability_status = 'maintenance'

    # 4e. Ongoing (Checked Out) rental #1 — Tesla Model 3 (ready to demonstrate Return Wizard!)
    r5_pickup = now - timedelta(days=3)
    r5_return = now + timedelta(days=1)
    r5 = Rental.create({
        'partner_id': cust_marcus.id,
        'driver_license_no': 'TX-6109453',
        'vehicle_id': v_tesla_m3.id,
        'pickup_date': r5_pickup,
        'return_date': r5_return,
        'pickup_odometer': 18500.0,
        'notes': 'EV corporate trip to Dallas — Supercharger card included.',
    })
    r5.action_confirm()
    r5.action_checkout()

    # 4f. Ongoing (Checked Out) rental #2 — BMW X5
    r6_pickup = now - timedelta(days=2)
    r6_return = now + timedelta(days=3)
    r6 = Rental.create({
        'partner_id': cust_elena.id,
        'driver_license_no': 'TX-9048112',
        'vehicle_id': v_bmw_x5.id,
        'pickup_date': r6_pickup,
        'return_date': r6_return,
        'pickup_odometer': 9600.0,
        'notes': 'Family luxury SUV rental with child seat.',
    })
    r6.action_confirm()
    r6.action_checkout()

    # 4g. Reserved (Confirmed) upcoming rental — Toyota RAV4 Prime
    r7_pickup = now + timedelta(days=2)
    r7_return = now + timedelta(days=7)
    r7 = Rental.create({
        'partner_id': cust_sarah.id,
        'driver_license_no': 'TX-5520194',
        'vehicle_id': v_rav4.id,
        'pickup_date': r7_pickup,
        'return_date': r7_return,
        'pickup_odometer': 22400.0,
        'notes': 'Upcoming national park road trip reservation.',
    })
    r7.action_confirm()

    # 4h. Draft rental quotation — Mercedes C 300
    r8_pickup = now + timedelta(days=5)
    r8_return = now + timedelta(days=9)
    Rental.create({
        'partner_id': cust_apex.id,
        'driver_license_no': 'TX-8841290',
        'vehicle_id': v_c300.id,
        'pickup_date': r8_pickup,
        'return_date': r8_return,
        'pickup_odometer': 12440.0,
        'notes': 'Draft quote for visiting VIP client.',
    })

    # --- 5. Dealership Vehicle Sale (Ford Mustang GT -> Sold) ---
    sale_product = env.ref('car_dealership_rental.product_vehicle_sale')
    so_mustang = env['sale.order'].create({
        'partner_id': cust_marcus.id,
        'dealership_vehicle_id': v_mustang.id,
        'order_line': [
            Command.create({
                'product_id': sale_product.id,
                'name': f'Vehicle Sale: {v_mustang.name} (VIN: {v_mustang.vin_sn})',
                'product_uom_qty': 1.0,
                'price_unit': v_mustang.sale_price,
                'vehicle_id': v_mustang.id,
            })
        ],
    })
    so_mustang.action_confirm()
    so_mustang._create_invoices()

    # --- 6. Vehicle Cost Ledger Entries (car.vehicle.cost) ---
    Cost = env['car.vehicle.cost']
    today = fields.Date.today()
    cost_entries = [
        (v_bmw_330i, 'Pre-delivery inspection & certification', 'acquisition', 450.0, vendor_care, 14200.0, today - timedelta(days=30), None),
        (v_bmw_330i, 'Full synthetic oil & filter service', 'maintenance', 210.0, vendor_care, 15620.0, today - timedelta(days=12), r1),
        (v_bmw_330i, 'Premium interior & exterior detailing', 'detailing', 165.0, vendor_detail, 16480.0, today - timedelta(days=6), r2),
        (v_bmw_330i, 'Quarterly commercial fleet insurance', 'insurance', 680.0, vendor_ins, 14200.0, today - timedelta(days=25), None),

        (v_tesla_m3, 'Annual EV registration & inspection', 'registration', 320.0, None, 18500.0, today - timedelta(days=28), None),
        (v_tesla_m3, 'Supercharger fleet account refill', 'fuel', 145.0, None, 18500.0, today - timedelta(days=5), r5),
        (v_tesla_m3, 'Ceramic wash & cabin sanitization', 'detailing', 120.0, vendor_detail, 18500.0, today - timedelta(days=4), None),

        (v_rav4, 'All-season tire rotation & alignment', 'maintenance', 180.0, vendor_tires, 22400.0, today - timedelta(days=15), None),
        (v_rav4, 'Quarterly commercial fleet insurance', 'insurance', 540.0, vendor_ins, 22400.0, today - timedelta(days=25), None),

        (v_c300, 'Executive showroom detailing', 'detailing', 240.0, vendor_detail, 12440.0, today - timedelta(days=7), r3),
        (v_c300, 'Quarterly commercial fleet insurance', 'insurance', 720.0, vendor_ins, 11800.0, today - timedelta(days=25), None),

        (v_bmw_x5, 'Paint protection film front package', 'acquisition', 1250.0, vendor_detail, 9600.0, today - timedelta(days=22), None),
        (v_bmw_x5, 'Quarterly luxury fleet insurance', 'insurance', 890.0, vendor_ins, 9600.0, today - timedelta(days=20), None),

        (v_camry, 'Front & rear brake pad replacement', 'maintenance', 485.0, vendor_tires, 32280.0, today - timedelta(days=2), None),
        (v_camry, 'Minor bumper scuff touch-up', 'damage_repair', 310.0, vendor_care, 32280.0, today - timedelta(days=1), r4),

        (v_porsche, 'Multi-point Porsche dealership prep', 'acquisition', 1450.0, vendor_care, 4150.0, today - timedelta(days=14), None),
        (v_porsche, 'Concours showroom ceramic detailing', 'detailing', 650.0, vendor_detail, 4150.0, today - timedelta(days=10), None),

        (v_mustang, 'Dealership reconditioning & safety check', 'acquisition', 820.0, vendor_care, 6800.0, today - timedelta(days=19), None),
        (v_mustang, 'Showroom delivery detailing', 'detailing', 280.0, vendor_detail, 6800.0, today - timedelta(days=16), None),
    ]

    for veh, desc, cat, amt, vendor, odo, dt, rental in cost_entries:
        Cost.create({
            'name': desc,
            'vehicle_id': veh.id,
            'category': cat,
            'amount': amt,
            'vendor_id': vendor.id if vendor else False,
            'odometer_value': odo,
            'date': dt,
            'rental_order_id': rental.id if rental else False,
            'state': 'confirmed',
        })

    env.cr.commit()
    print('Successfully seeded 8 vehicles, 8 rental orders, 1 dealership sale, and 19 cost ledger entries!')


seed_demo_data(env)
