import math
from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError
from odoo.fields import Command


class CarRentalOrder(models.Model):
    _name = 'car.rental.order'
    _description = 'Car Rental Order'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'pickup_date desc, id desc'

    name = fields.Char(
        string='Rental Reference',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _('New'),
        index=True,
    )
    partner_id = fields.Many2one(
        'res.partner',
        string='Customer',
        required=True,
        tracking=True,
    )
    driver_license_no = fields.Char(string='Driver License No.', tracking=True)
    user_id = fields.Many2one(
        'res.users',
        string='Salesperson',
        default=lambda self: self.env.user,
        tracking=True,
    )
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        required=True,
        default=lambda self: self.env.company,
    )
    currency_id = fields.Many2one(
        'res.currency',
        string='Currency',
        related='company_id.currency_id',
        store=True,
        readonly=True,
    )
    vehicle_id = fields.Many2one(
        'fleet.vehicle',
        string='Vehicle',
        required=True,
        domain="[('usage_type', 'in', ('rental', 'both')), ('availability_status', '!=', 'sold')]",
        tracking=True,
    )
    odometer_unit = fields.Selection(
        related='vehicle_id.odometer_unit',
        string='Distance Unit',
        readonly=True,
    )

    # --- Dates & Duration ---
    pickup_date = fields.Datetime(
        string='Pickup Date',
        required=True,
        default=fields.Datetime.now,
        tracking=True,
    )
    return_date = fields.Datetime(
        string='Expected Return Date',
        required=True,
        tracking=True,
    )
    actual_return_date = fields.Datetime(
        string='Actual Return Date',
        tracking=True,
        copy=False,
    )
    rental_days = fields.Integer(
        string='Rental Days',
        compute='_compute_rental_days',
        store=True,
        help='Computed rental duration in whole days (minimum 1 day).',
    )

    # --- Mileage-Based Rental Pricing ---
    daily_rate = fields.Monetary(
        string='Daily Rate',
        required=True,
        tracking=True,
    )
    included_distance_per_day = fields.Float(
        string='Included Distance / Day',
        required=True,
        default=200.0,
        tracking=True,
    )
    included_distance_total = fields.Float(
        string='Total Included Distance',
        compute='_compute_distance_metrics',
        store=True,
    )
    excess_distance_rate = fields.Monetary(
        string='Excess Distance Rate',
        required=True,
        tracking=True,
        help='Fee charged per km/mi driven beyond Total Included Distance.',
    )
    security_deposit = fields.Monetary(string='Security Deposit')

    # --- Odometer & Excess-Distance Metrics ---
    pickup_odometer = fields.Float(
        string='Pickup Odometer',
        tracking=True,
        copy=False,
    )
    return_odometer = fields.Float(
        string='Return Odometer',
        tracking=True,
        copy=False,
    )
    pickup_odometer_log_id = fields.Many2one(
        'fleet.vehicle.odometer',
        string='Pickup Odometer Log',
        readonly=True,
        copy=False,
    )
    return_odometer_log_id = fields.Many2one(
        'fleet.vehicle.odometer',
        string='Return Odometer Log',
        readonly=True,
        copy=False,
    )
    distance_driven = fields.Float(
        string='Distance Driven',
        compute='_compute_distance_metrics',
        store=True,
    )
    excess_distance = fields.Float(
        string='Excess Distance',
        compute='_compute_distance_metrics',
        store=True,
    )

    # --- Billing Breakdown ---
    base_rental_amount = fields.Monetary(
        string='Base Rental Amount',
        compute='_compute_amounts',
        store=True,
    )
    excess_distance_amount = fields.Monetary(
        string='Excess Distance Fee',
        compute='_compute_amounts',
        store=True,
    )
    extra_charges_amount = fields.Monetary(
        string='Extra Charges',
        default=0.0,
        tracking=True,
        help='Fuel refill, cleaning, late return, or damage charges added at return.',
    )
    extra_charges_note = fields.Char(string='Extra Charges Description')
    total_amount = fields.Monetary(
        string='Total Rental Amount',
        compute='_compute_amounts',
        store=True,
    )

    # --- Sales & Automated Invoicing Links ---
    sale_order_id = fields.Many2one(
        'sale.order',
        string='Sales Order',
        readonly=True,
        copy=False,
    )
    excess_sale_line_id = fields.Many2one(
        'sale.order.line',
        string='Excess Distance Order Line',
        readonly=True,
        copy=False,
    )
    excess_billed = fields.Boolean(
        string='Excess Distance Billed',
        default=False,
        readonly=True,
        copy=False,
    )
    invoice_ids = fields.Many2many(
        'account.move',
        string='Invoices',
        compute='_compute_invoices',
    )
    invoice_count = fields.Integer(
        string='Invoice Count',
        compute='_compute_invoices',
    )

    state = fields.Selection(
        [
            ('draft', 'Draft'),
            ('confirmed', 'Reserved'),
            ('ongoing', 'Checked Out'),
            ('returned', 'Returned'),
            ('invoiced', 'Invoiced'),
            ('cancelled', 'Cancelled'),
        ],
        string='Status',
        default='draft',
        required=True,
        tracking=True,
        copy=False,
    )
    notes = fields.Text(string='Terms & Notes')

    # --- Computed Fields ---
    @api.depends('pickup_date', 'return_date', 'actual_return_date')
    def _compute_rental_days(self):
        for order in self:
            end_dt = order.actual_return_date or order.return_date
            if order.pickup_date and end_dt and end_dt > order.pickup_date:
                delta_seconds = (end_dt - order.pickup_date).total_seconds()
                order.rental_days = max(1, math.ceil(delta_seconds / 86400.0))
            else:
                order.rental_days = 1

    @api.depends('rental_days', 'included_distance_per_day', 'pickup_odometer', 'return_odometer')
    def _compute_distance_metrics(self):
        for order in self:
            included_total = (order.rental_days or 0) * (order.included_distance_per_day or 0.0)
            order.included_distance_total = included_total
            if order.return_odometer and order.return_odometer >= order.pickup_odometer:
                driven = order.return_odometer - order.pickup_odometer
            else:
                driven = 0.0
            order.distance_driven = driven
            order.excess_distance = max(0.0, driven - included_total)

    @api.depends(
        'rental_days',
        'daily_rate',
        'excess_distance',
        'excess_distance_rate',
        'extra_charges_amount',
    )
    def _compute_amounts(self):
        for order in self:
            base = (order.rental_days or 0) * (order.daily_rate or 0.0)
            excess = (order.excess_distance or 0.0) * (order.excess_distance_rate or 0.0)
            extra = order.extra_charges_amount or 0.0
            order.base_rental_amount = base
            order.excess_distance_amount = excess
            order.total_amount = base + excess + extra

    @api.depends('sale_order_id.invoice_ids')
    def _compute_invoices(self):
        for order in self:
            invoices = order.sale_order_id.invoice_ids if order.sale_order_id else self.env['account.move']
            order.invoice_ids = invoices
            order.invoice_count = len(invoices)

    # --- Onchanges ---
    @api.onchange('vehicle_id')
    def _onchange_vehicle_id(self):
        if self.vehicle_id:
            self.daily_rate = self.vehicle_id.daily_rate
            self.included_distance_per_day = self.vehicle_id.included_distance_per_day
            self.excess_distance_rate = self.vehicle_id.excess_distance_rate
            self.security_deposit = self.vehicle_id.security_deposit
            if not self.pickup_odometer:
                self.pickup_odometer = self.vehicle_id.odometer

    # --- Constraints ---
    @api.constrains('pickup_date', 'return_date')
    def _check_dates(self):
        for order in self:
            if order.pickup_date and order.return_date and order.return_date < order.pickup_date:
                raise ValidationError(_('Expected Return Date cannot be earlier than Pickup Date.'))

    @api.constrains('pickup_odometer', 'return_odometer')
    def _check_odometer(self):
        for order in self:
            if order.pickup_odometer < 0 or order.return_odometer < 0:
                raise ValidationError(_('Odometer readings cannot be negative.'))
            if order.return_odometer and order.return_odometer < order.pickup_odometer:
                raise ValidationError(
                    _('Return Odometer (%(ret)s) cannot be less than Pickup Odometer (%(pick)s).')
                    % {'ret': order.return_odometer, 'pick': order.pickup_odometer}
                )

    @api.constrains('daily_rate', 'included_distance_per_day', 'excess_distance_rate', 'extra_charges_amount')
    def _check_non_negative_rates(self):
        for order in self:
            if any(
                v < 0
                for v in (
                    order.daily_rate,
                    order.included_distance_per_day,
                    order.excess_distance_rate,
                    order.extra_charges_amount,
                )
            ):
                raise ValidationError(_('Rates, distance allowances, and extra charges cannot be negative.'))

    def _check_vehicle_overlap(self):
        for order in self:
            overlapping = self.search(
                [
                    ('id', '!=', order.id),
                    ('vehicle_id', '=', order.vehicle_id.id),
                    ('state', 'in', ('confirmed', 'ongoing')),
                    ('pickup_date', '<', order.return_date),
                    ('return_date', '>', order.pickup_date),
                ],
                limit=1,
            )
            if overlapping:
                raise ValidationError(
                    _(
                        'Vehicle %(vehicle)s is already reserved or checked out under %(ref)s during the requested period.'
                    )
                    % {'vehicle': order.vehicle_id.name, 'ref': overlapping.name}
                )

    # --- CRUD Overrides ---
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('car.rental.order') or _('New')
            if vals.get('vehicle_id'):
                vehicle = self.env['fleet.vehicle'].browse(vals['vehicle_id'])
                vals.setdefault('daily_rate', vehicle.daily_rate)
                vals.setdefault('included_distance_per_day', vehicle.included_distance_per_day)
                vals.setdefault('excess_distance_rate', vehicle.excess_distance_rate)
                vals.setdefault('security_deposit', vehicle.security_deposit)
                vals.setdefault('pickup_odometer', vehicle.odometer)
        return super().create(vals_list)

    # --- Workflow Actions ---
    def action_confirm(self):
        rental_product = self.env.ref('car_dealership_rental.product_vehicle_rental', raise_if_not_found=False)
        if not rental_product:
            raise UserError(_('Default Vehicle Rental product is missing.'))

        for order in self:
            if order.state != 'draft':
                raise UserError(_('Only draft rental orders can be confirmed.'))
            if order.vehicle_id.availability_status == 'sold':
                raise UserError(_('Cannot rent a vehicle that has been sold.'))
            order._check_vehicle_overlap()

            unit_label = dict(order.vehicle_id._fields['odometer_unit'].selection).get(
                order.odometer_unit, order.odometer_unit
            )
            line_desc = _(
                'Vehicle Rental: %(vehicle)s (%(days)s day(s), includes %(inc).0f %(unit)s; excess @ %(rate).2f/%(unit)s)'
            ) % {
                'vehicle': order.vehicle_id.name,
                'days': order.rental_days,
                'inc': order.included_distance_total,
                'unit': unit_label,
                'rate': order.excess_distance_rate,
            }

            sale_order = self.env['sale.order'].create(
                {
                    'partner_id': order.partner_id.id,
                    'user_id': order.user_id.id,
                    'company_id': order.company_id.id,
                    'origin': order.name,
                    'rental_order_id': order.id,
                    'order_line': [
                        Command.create(
                            {
                                'product_id': rental_product.id,
                                'name': line_desc,
                                'product_uom_qty': order.rental_days,
                                'price_unit': order.daily_rate,
                                'vehicle_id': order.vehicle_id.id,
                            }
                        )
                    ],
                }
            )
            sale_order.action_confirm()

            order.write(
                {
                    'sale_order_id': sale_order.id,
                    'state': 'confirmed',
                }
            )
            if order.vehicle_id.availability_status == 'available':
                order.vehicle_id.availability_status = 'reserved'

    def action_checkout(self):
        for order in self:
            if order.state != 'confirmed':
                raise UserError(_('Only confirmed rental orders can be checked out.'))
            if not order.pickup_odometer:
                order.pickup_odometer = order.vehicle_id.odometer

            if order.pickup_odometer > 0:
                odo_log = self.env['fleet.vehicle.odometer'].create(
                    {
                        'vehicle_id': order.vehicle_id.id,
                        'value': order.pickup_odometer,
                        'date': fields.Date.context_today(order),
                        'driver_id': order.partner_id.id,
                    }
                )
                order.pickup_odometer_log_id = odo_log.id

            order.vehicle_id.write(
                {
                    'availability_status': 'rented',
                    'driver_id': order.partner_id.id,
                }
            )
            order.state = 'ongoing'

    def action_open_return_wizard(self):
        self.ensure_one()
        if self.state != 'ongoing':
            raise UserError(_('Only checked-out rentals can be returned.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Return Vehicle & Automated Excess Billing'),
            'res_model': 'car.rental.return.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_rental_order_id': self.id,
                'default_actual_return_date': fields.Datetime.now(),
                'default_return_odometer': self.pickup_odometer,
            },
        }

    def _complete_return(
        self,
        return_odometer,
        actual_return_date=None,
        extra_charges_amount=0.0,
        extra_charges_note=False,
        auto_create_invoice=True,
    ):
        """Process vehicle return, log return odometer, and automate excess-distance billing."""
        self.ensure_one()
        if self.state != 'ongoing':
            raise UserError(_('Only checked-out rentals can be returned.'))
        if return_odometer < self.pickup_odometer:
            raise ValidationError(
                _('Return Odometer (%(ret)s) cannot be less than Pickup Odometer (%(pick)s).')
                % {'ret': return_odometer, 'pick': self.pickup_odometer}
            )

        actual_return_date = actual_return_date or fields.Datetime.now()

        # Record return odometer on Fleet Vehicle
        odo_log = self.env['fleet.vehicle.odometer'].create(
            {
                'vehicle_id': self.vehicle_id.id,
                'value': return_odometer,
                'date': fields.Date.context_today(self),
                'driver_id': self.partner_id.id,
            }
        )

        self.write(
            {
                'actual_return_date': actual_return_date,
                'return_odometer': return_odometer,
                'return_odometer_log_id': odo_log.id,
                'extra_charges_amount': extra_charges_amount,
                'extra_charges_note': extra_charges_note,
                'state': 'returned',
            }
        )

        # Release vehicle back to available
        self.vehicle_id.write(
            {
                'availability_status': 'available',
                'driver_id': False,
            }
        )

        # Sync rental days on base Sales Order line if actual duration exceeded planned days
        self._sync_sale_order_and_bill_excess(auto_create_invoice=auto_create_invoice)

    def _sync_sale_order_and_bill_excess(self, auto_create_invoice=True):
        """Append excess-distance & extra charge lines to the linked Sales Order and optionally invoice."""
        self.ensure_one()
        if not self.sale_order_id:
            return

        sale_order = self.sale_order_id
        unit_label = dict(self.vehicle_id._fields['odometer_unit'].selection).get(
            self.odometer_unit, self.odometer_unit
        )

        # Update base rental line quantity if actual rental_days grew
        rental_product = self.env.ref('car_dealership_rental.product_vehicle_rental', raise_if_not_found=False)
        if rental_product:
            base_line = sale_order.order_line.filtered(
                lambda l: l.product_id == rental_product and not l.is_excess_distance_line
            )[:1]
            if base_line and base_line.product_uom_qty != self.rental_days:
                base_line.product_uom_qty = self.rental_days

        # Automated Excess-Distance Billing Line
        if self.excess_distance > 0 and not self.excess_billed:
            excess_product = self.env.ref(
                'car_dealership_rental.product_excess_distance', raise_if_not_found=False
            )
            if not excess_product:
                raise UserError(_('Default Excess Distance Fee product is missing.'))

            excess_desc = _(
                'Excess Distance Charge: %(vehicle)s — Driven %(driven).1f %(unit)s '
                '(Allowed: %(allowed).1f %(unit)s, Excess: %(excess).1f %(unit)s @ %(rate).2f/%(unit)s)'
            ) % {
                'vehicle': self.vehicle_id.name,
                'driven': self.distance_driven,
                'allowed': self.included_distance_total,
                'excess': self.excess_distance,
                'rate': self.excess_distance_rate,
                'unit': unit_label,
            }
            excess_line = self.env['sale.order.line'].create(
                {
                    'order_id': sale_order.id,
                    'product_id': excess_product.id,
                    'name': excess_desc,
                    'product_uom_qty': self.excess_distance,
                    'price_unit': self.excess_distance_rate,
                    'vehicle_id': self.vehicle_id.id,
                    'is_excess_distance_line': True,
                }
            )
            self.write(
                {
                    'excess_sale_line_id': excess_line.id,
                    'excess_billed': True,
                }
            )
            self.message_post(
                body=_(
                    'Automated excess-distance billing added: %(excess).1f %(unit)s × %(rate).2f = %(amt).2f.'
                )
                % {
                    'excess': self.excess_distance,
                    'unit': unit_label,
                    'rate': self.excess_distance_rate,
                    'amt': self.excess_distance_amount,
                }
            )

        # Extra charges (fuel, cleaning, damage, etc.)
        if self.extra_charges_amount > 0:
            extra_product = self.env.ref(
                'car_dealership_rental.product_rental_extra_charges', raise_if_not_found=False
            )
            if extra_product:
                self.env['sale.order.line'].create(
                    {
                        'order_id': sale_order.id,
                        'product_id': extra_product.id,
                        'name': self.extra_charges_note or _('Rental Extra Charges: %s') % self.vehicle_id.name,
                        'product_uom_qty': 1.0,
                        'price_unit': self.extra_charges_amount,
                        'vehicle_id': self.vehicle_id.id,
                    }
                )

        # Automatically generate customer invoice if requested and invoiceable lines exist
        if auto_create_invoice and sale_order.invoice_status == 'to invoice':
            invoices = sale_order._create_invoices()
            if invoices:
                self.state = 'invoiced'
                self.message_post(
                    body=_('Automated customer invoice generated: %s')
                    % ', '.join(inv.display_name or _('Draft Invoice') for inv in invoices)
                )

    def action_create_invoice(self):
        self.ensure_one()
        if not self.sale_order_id:
            raise UserError(_('No linked Sales Order found to invoice.'))
        if self.sale_order_id.invoice_status != 'to invoice':
            raise UserError(_('There are no uninvoiced lines on the linked Sales Order.'))
        invoices = self.sale_order_id._create_invoices()
        if invoices:
            self.state = 'invoiced'
        return self.action_view_invoices()

    def action_cancel(self):
        for order in self:
            if order.state in ('returned', 'invoiced'):
                raise UserError(_('Cannot cancel a rental that has already been returned or invoiced.'))
            if order.sale_order_id and order.sale_order_id.state != 'cancel':
                order.sale_order_id._action_cancel()
            if order.vehicle_id.availability_status in ('reserved', 'rented'):
                order.vehicle_id.write({'availability_status': 'available', 'driver_id': False})
            order.state = 'cancelled'

    def action_reset_draft(self):
        for order in self:
            if order.state != 'cancelled':
                raise UserError(_('Only cancelled rental orders can be reset to draft.'))
            order.write({'state': 'draft', 'sale_order_id': False, 'excess_billed': False, 'excess_sale_line_id': False})

    def action_view_sale_order(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Sales Order'),
            'res_model': 'sale.order',
            'res_id': self.sale_order_id.id,
            'view_mode': 'form',
        }

    def action_view_invoices(self):
        self.ensure_one()
        invoices = self.invoice_ids
        action = {
            'type': 'ir.actions.act_window',
            'name': _('Customer Invoices'),
            'res_model': 'account.move',
            'view_mode': 'list,form',
            'domain': [('id', 'in', invoices.ids)],
        }
        if len(invoices) == 1:
            action.update({'view_mode': 'form', 'res_id': invoices.id})
        return action
