from datetime import datetime, timedelta
from odoo.exceptions import ValidationError
from odoo.fields import Command
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestCarDealershipRental(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.brand = cls.env['fleet.vehicle.model.brand'].create({'name': 'Toyota'})
        cls.model = cls.env['fleet.vehicle.model'].create({
            'name': 'Camry Hybrid',
            'brand_id': cls.brand.id,
        })
        cls.customer = cls.env['res.partner'].create({
            'name': 'Alex Rivera',
            'email': 'alex.rivera@example.com',
        })
        cls.vehicle = cls.env['fleet.vehicle'].create({
            'model_id': cls.model.id,
            'license_plate': 'CDR-2026',
            'vin_sn': 'VIN1234567890',
            'usage_type': 'both',
            'net_car_value': 20000.0,
            'sale_price': 28500.0,
            'daily_rate': 60.0,
            'included_distance_per_day': 200.0,
            'excess_distance_rate': 0.50,
            'security_deposit': 300.0,
            'odometer_unit': 'kilometers',
        })
        # Initial odometer reading
        cls.env['fleet.vehicle.odometer'].create({
            'vehicle_id': cls.vehicle.id,
            'value': 10000.0,
        })

    def test_01_vehicle_cost_tracking_and_profitability(self):
        """Verify total vehicle cost aggregates purchase value, fleet services, and custom cost entries."""
        service_type = self.env['fleet.service.type'].create({
            'name': 'Brake Pad Replacement',
            'category': 'service',
        })
        self.env['fleet.vehicle.log.services'].create({
            'vehicle_id': self.vehicle.id,
            'service_type_id': service_type.id,
            'amount': 450.0,
            'state': 'done',
        })
        self.env['car.vehicle.cost'].create([
            {
                'name': 'Full Detailing',
                'vehicle_id': self.vehicle.id,
                'category': 'detailing',
                'amount': 150.0,
                'state': 'confirmed',
            },
            {
                'name': 'Cancelled Quote',
                'vehicle_id': self.vehicle.id,
                'category': 'other',
                'amount': 999.0,
                'state': 'cancelled',
            },
        ])

        self.vehicle.invalidate_recordset()
        self.assertAlmostEqual(self.vehicle.service_cost_total, 450.0)
        self.assertAlmostEqual(self.vehicle.custom_cost_total, 150.0)
        self.assertAlmostEqual(self.vehicle.total_vehicle_cost, 20600.0)
        self.assertAlmostEqual(self.vehicle.cost_per_distance, 2.06)

    def test_02_mileage_rental_and_automated_excess_billing(self):
        """Verify full rental lifecycle, odometer logging, excess-distance SO line, and auto-invoicing."""
        pickup = datetime(2026, 6, 1, 9, 0, 0)
        planned_return = pickup + timedelta(days=3)

        rental = self.env['car.rental.order'].create({
            'partner_id': self.customer.id,
            'vehicle_id': self.vehicle.id,
            'pickup_date': pickup,
            'return_date': planned_return,
            'pickup_odometer': 10000.0,
        })

        # Defaults inherited from vehicle
        self.assertEqual(rental.rental_days, 3)
        self.assertAlmostEqual(rental.daily_rate, 60.0)
        self.assertAlmostEqual(rental.included_distance_total, 600.0)
        self.assertAlmostEqual(rental.base_rental_amount, 180.0)

        # Confirm reservation -> creates & confirms Sales Order
        rental.action_confirm()
        self.assertEqual(rental.state, 'confirmed')
        self.assertEqual(self.vehicle.availability_status, 'reserved')
        self.assertTrue(rental.sale_order_id)
        self.assertEqual(rental.sale_order_id.state, 'sale')
        self.assertEqual(len(rental.sale_order_id.order_line), 1)

        # Check out vehicle
        rental.action_checkout()
        self.assertEqual(rental.state, 'ongoing')
        self.assertEqual(self.vehicle.availability_status, 'rented')
        self.assertEqual(self.vehicle.driver_id, self.customer)
        self.assertTrue(rental.pickup_odometer_log_id)

        # Return vehicle with 850 km driven (250 km excess @ 0.50 = 125.0) + 40.0 fuel charge
        wizard = self.env['car.rental.return.wizard'].create({
            'rental_order_id': rental.id,
            'actual_return_date': planned_return,
            'return_odometer': 10850.0,
            'extra_charges_amount': 40.0,
            'extra_charges_note': 'Fuel refill',
            'auto_create_invoice': True,
        })
        self.assertAlmostEqual(wizard.preview_distance_driven, 850.0)
        self.assertAlmostEqual(wizard.preview_excess_distance, 250.0)
        self.assertAlmostEqual(wizard.preview_excess_amount, 125.0)

        wizard.action_confirm_return()

        # Verify rental calculations & state
        self.assertEqual(rental.state, 'invoiced')
        self.assertAlmostEqual(rental.distance_driven, 850.0)
        self.assertAlmostEqual(rental.excess_distance, 250.0)
        self.assertAlmostEqual(rental.excess_distance_amount, 125.0)
        self.assertAlmostEqual(rental.total_amount, 345.0)  # 180 + 125 + 40
        self.assertTrue(rental.excess_billed)
        self.assertTrue(rental.excess_sale_line_id.is_excess_distance_line)
        self.assertEqual(rental.return_odometer_log_id.value, 10850.0)
        self.assertEqual(self.vehicle.availability_status, 'available')

        # Verify Sales Order lines & automated invoice
        self.assertEqual(len(rental.sale_order_id.order_line), 3)
        self.assertEqual(rental.invoice_count, 1)
        invoice = rental.invoice_ids[0]
        self.assertEqual(invoice.move_type, 'out_invoice')
        self.assertAlmostEqual(invoice.amount_untaxed, 345.0)

        # Verify vehicle revenue tracking
        self.vehicle.invalidate_recordset()
        self.assertAlmostEqual(self.vehicle.total_rental_revenue, 345.0)
        self.assertAlmostEqual(self.vehicle.total_excess_revenue, 125.0)

    def test_03_overlap_and_odometer_constraints(self):
        """Verify overlapping reservations and invalid return odometer readings are rejected."""
        pickup = datetime(2026, 7, 1, 10, 0, 0)
        ret = pickup + timedelta(days=2)

        first = self.env['car.rental.order'].create({
            'partner_id': self.customer.id,
            'vehicle_id': self.vehicle.id,
            'pickup_date': pickup,
            'return_date': ret,
            'pickup_odometer': 11000.0,
        })
        first.action_confirm()

        second = self.env['car.rental.order'].create({
            'partner_id': self.customer.id,
            'vehicle_id': self.vehicle.id,
            'pickup_date': pickup + timedelta(days=1),
            'return_date': ret + timedelta(days=2),
            'pickup_odometer': 11000.0,
        })
        with self.assertRaises(ValidationError):
            second.action_confirm()

        first.action_checkout()
        bad_wizard = self.env['car.rental.return.wizard'].create({
            'rental_order_id': first.id,
            'actual_return_date': ret,
            'return_odometer': 10500.0,  # Less than pickup_odometer
        })
        with self.assertRaises(ValidationError):
            bad_wizard.action_confirm_return()

    def test_04_dealership_vehicle_sale(self):
        """Verify confirming a dealership Sales Order marks the vehicle as Sold and updates profit."""
        sale_product = self.env.ref('car_dealership_rental.product_vehicle_sale')
        so = self.env['sale.order'].create({
            'partner_id': self.customer.id,
            'dealership_vehicle_id': self.vehicle.id,
            'order_line': [
                Command.create({
                    'product_id': sale_product.id,
                    'name': f'Vehicle Sale: {self.vehicle.name}',
                    'product_uom_qty': 1.0,
                    'price_unit': 28500.0,
                    'vehicle_id': self.vehicle.id,
                })
            ],
        })
        so.action_confirm()

        self.vehicle.invalidate_recordset()
        self.assertEqual(self.vehicle.availability_status, 'sold')
        self.assertEqual(self.vehicle.driver_id, self.customer)
        self.assertAlmostEqual(self.vehicle.total_sale_revenue, 28500.0)
        self.assertAlmostEqual(self.vehicle.net_profit, 8500.0)
