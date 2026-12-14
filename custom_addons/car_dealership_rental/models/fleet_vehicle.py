from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError


class FleetVehicle(models.Model):
    _inherit = 'fleet.vehicle'

    # --- Dealership & Rental Classification ---
    usage_type = fields.Selection(
        [
            ('dealership', 'For Sale (Dealership)'),
            ('rental', 'For Rent (Rental Fleet)'),
            ('both', 'Sale & Rent'),
        ],
        string='Business Usage',
        default='rental',
        required=True,
        tracking=True,
    )
    availability_status = fields.Selection(
        [
            ('available', 'Available'),
            ('reserved', 'Reserved'),
            ('rented', 'Rented'),
            ('maintenance', 'In Maintenance'),
            ('sold', 'Sold'),
        ],
        string='Availability',
        default='available',
        required=True,
        tracking=True,
    )
    sale_price = fields.Monetary(
        string='Dealership Sale Price',
        currency_field='currency_id',
        tracking=True,
    )

    # --- Mileage-Based Rental Pricing Defaults ---
    daily_rate = fields.Monetary(
        string='Daily Rental Rate',
        currency_field='currency_id',
        default=50.0,
        tracking=True,
    )
    included_distance_per_day = fields.Float(
        string='Included Distance / Day',
        default=200.0,
        help='Free distance allowance included per rental day (in vehicle odometer unit).',
        tracking=True,
    )
    excess_distance_rate = fields.Monetary(
        string='Excess Distance Rate',
        currency_field='currency_id',
        default=0.35,
        help='Rate billed per unit of distance exceeding the included rental allowance.',
        tracking=True,
    )
    security_deposit = fields.Monetary(
        string='Security Deposit',
        currency_field='currency_id',
        default=250.0,
    )

    # --- Relational Links ---
    custom_cost_ids = fields.One2many(
        'car.vehicle.cost',
        'vehicle_id',
        string='Vehicle Cost Entries',
    )
    rental_order_ids = fields.One2many(
        'car.rental.order',
        'vehicle_id',
        string='Rental Orders',
    )
    dealership_sale_order_ids = fields.One2many(
        'sale.order',
        'dealership_vehicle_id',
        string='Dealership Sales Orders',
    )

    # --- Cost Tracking & Profitability Analytics ---
    service_cost_total = fields.Monetary(
        string='Fleet Services Cost',
        currency_field='currency_id',
        compute='_compute_financial_metrics',
        store=True,
    )
    contract_cost_total = fields.Monetary(
        string='Fleet Contracts Cost',
        currency_field='currency_id',
        compute='_compute_financial_metrics',
        store=True,
    )
    custom_cost_total = fields.Monetary(
        string='Other Vehicle Costs',
        currency_field='currency_id',
        compute='_compute_financial_metrics',
        store=True,
    )
    total_vehicle_cost = fields.Monetary(
        string='Total Vehicle Cost',
        currency_field='currency_id',
        compute='_compute_financial_metrics',
        store=True,
        help='Purchase Value + Fleet Services + Fleet Contracts + Confirmed Vehicle Cost Entries.',
    )
    total_rental_revenue = fields.Monetary(
        string='Total Rental Revenue',
        currency_field='currency_id',
        compute='_compute_financial_metrics',
        store=True,
    )
    total_excess_revenue = fields.Monetary(
        string='Excess-Distance Revenue',
        currency_field='currency_id',
        compute='_compute_financial_metrics',
        store=True,
    )
    total_sale_revenue = fields.Monetary(
        string='Dealership Sale Revenue',
        currency_field='currency_id',
        compute='_compute_financial_metrics',
        store=True,
    )
    net_profit = fields.Monetary(
        string='Net Profit / Loss',
        currency_field='currency_id',
        compute='_compute_financial_metrics',
        store=True,
    )
    cost_per_distance = fields.Monetary(
        string='Cost per Distance Unit',
        currency_field='currency_id',
        compute='_compute_cost_per_distance',
    )

    # --- Smart Button Counts ---
    rental_count = fields.Integer(
        string='Rentals',
        compute='_compute_dealership_counts',
    )
    custom_cost_count = fields.Integer(
        string='Cost Entries',
        compute='_compute_dealership_counts',
    )
    dealership_sale_count = fields.Integer(
        string='Vehicle Sales',
        compute='_compute_dealership_counts',
    )

    @api.constrains('daily_rate', 'included_distance_per_day', 'excess_distance_rate', 'sale_price', 'security_deposit')
    def _check_non_negative_pricing(self):
        for vehicle in self:
            if any(
                val < 0
                for val in (
                    vehicle.daily_rate,
                    vehicle.included_distance_per_day,
                    vehicle.excess_distance_rate,
                    vehicle.sale_price,
                    vehicle.security_deposit,
                )
            ):
                raise ValidationError(_('Pricing, allowance, and deposit values cannot be negative.'))

    @api.depends(
        'net_car_value',
        'log_services.amount',
        'log_services.state',
        'log_contracts.amount',
        'log_contracts.state',
        'custom_cost_ids.amount',
        'custom_cost_ids.state',
        'rental_order_ids.total_amount',
        'rental_order_ids.excess_distance_amount',
        'rental_order_ids.state',
        'dealership_sale_order_ids.amount_untaxed',
        'dealership_sale_order_ids.state',
    )
    def _compute_financial_metrics(self):
        for vehicle in self:
            service_cost = sum(
                vehicle.log_services.filtered(lambda s: s.state != 'cancelled').mapped('amount')
            )
            contract_cost = sum(
                vehicle.log_contracts.filtered(lambda c: c.state != 'closed').mapped('amount')
            )
            custom_cost = sum(
                vehicle.custom_cost_ids.filtered(lambda c: c.state == 'confirmed').mapped('amount')
            )
            total_cost = (vehicle.net_car_value or 0.0) + service_cost + contract_cost + custom_cost

            active_rentals = vehicle.rental_order_ids.filtered(
                lambda r: r.state in ('confirmed', 'ongoing', 'returned', 'invoiced')
            )
            rental_rev = sum(active_rentals.mapped('total_amount'))
            excess_rev = sum(
                active_rentals.filtered(lambda r: r.state in ('returned', 'invoiced')).mapped(
                    'excess_distance_amount'
                )
            )
            sale_rev = sum(
                vehicle.dealership_sale_order_ids.filtered(lambda so: so.state == 'sale').mapped(
                    'amount_untaxed'
                )
            )

            vehicle.service_cost_total = service_cost
            vehicle.contract_cost_total = contract_cost
            vehicle.custom_cost_total = custom_cost
            vehicle.total_vehicle_cost = total_cost
            vehicle.total_rental_revenue = rental_rev
            vehicle.total_excess_revenue = excess_rev
            vehicle.total_sale_revenue = sale_rev
            vehicle.net_profit = (rental_rev + sale_rev) - total_cost

    @api.depends('total_vehicle_cost', 'odometer')
    def _compute_cost_per_distance(self):
        for vehicle in self:
            vehicle.cost_per_distance = (
                vehicle.total_vehicle_cost / vehicle.odometer if vehicle.odometer > 0 else 0.0
            )

    def _compute_dealership_counts(self):
        for vehicle in self:
            vehicle.rental_count = len(vehicle.rental_order_ids)
            vehicle.custom_cost_count = len(vehicle.custom_cost_ids)
            vehicle.dealership_sale_count = len(vehicle.dealership_sale_order_ids)

    def action_view_rentals(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Rental Orders'),
            'res_model': 'car.rental.order',
            'view_mode': 'list,form,kanban,calendar',
            'domain': [('vehicle_id', '=', self.id)],
            'context': {'default_vehicle_id': self.id},
        }

    def action_view_vehicle_costs(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Vehicle Costs'),
            'res_model': 'car.vehicle.cost',
            'view_mode': 'list,form,pivot,graph',
            'domain': [('vehicle_id', '=', self.id)],
            'context': {'default_vehicle_id': self.id},
        }

    def action_view_dealership_sales(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Dealership Sales Orders'),
            'res_model': 'sale.order',
            'view_mode': 'list,form',
            'domain': [('dealership_vehicle_id', '=', self.id)],
            'context': {'default_dealership_vehicle_id': self.id},
        }

    def action_create_dealership_quotation(self):
        self.ensure_one()
        if self.usage_type == 'rental':
            raise UserError(_('This vehicle is configured for rental only. Change Business Usage to enable dealership sales.'))
        if self.availability_status == 'sold':
            raise UserError(_('This vehicle has already been marked as Sold.'))

        sale_product = self.env.ref('car_dealership_rental.product_vehicle_sale', raise_if_not_found=False)
        if not sale_product:
            raise UserError(_('Default Vehicle Sale product is missing.'))

        return {
            'type': 'ir.actions.act_window',
            'name': _('New Vehicle Sale Quotation'),
            'res_model': 'sale.order',
            'view_mode': 'form',
            'context': {
                'default_dealership_vehicle_id': self.id,
                'default_order_line': [
                    (
                        0,
                        0,
                        {
                            'product_id': sale_product.id,
                            'name': _('Vehicle Sale: %s (VIN: %s)') % (self.name, self.vin_sn or _('N/A')),
                            'product_uom_qty': 1.0,
                            'price_unit': self.sale_price or self.car_value or 0.0,
                            'vehicle_id': self.id,
                        },
                    )
                ],
            },
        }
