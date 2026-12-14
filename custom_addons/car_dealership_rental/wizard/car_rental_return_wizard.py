import math
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class CarRentalReturnWizard(models.TransientModel):
    _name = 'car.rental.return.wizard'
    _description = 'Return Vehicle & Excess-Distance Billing Wizard'

    rental_order_id = fields.Many2one(
        'car.rental.order',
        string='Rental Order',
        required=True,
        readonly=True,
    )
    vehicle_id = fields.Many2one(
        related='rental_order_id.vehicle_id',
        readonly=True,
    )
    currency_id = fields.Many2one(
        related='rental_order_id.currency_id',
        readonly=True,
    )
    odometer_unit = fields.Selection(
        related='rental_order_id.odometer_unit',
        readonly=True,
    )
    pickup_odometer = fields.Float(
        related='rental_order_id.pickup_odometer',
        readonly=True,
    )
    excess_distance_rate = fields.Monetary(
        related='rental_order_id.excess_distance_rate',
        readonly=True,
    )
    actual_return_date = fields.Datetime(
        string='Actual Return Date',
        required=True,
        default=fields.Datetime.now,
    )
    return_odometer = fields.Float(
        string='Return Odometer',
        required=True,
    )
    extra_charges_amount = fields.Monetary(
        string='Extra Charges',
        default=0.0,
        help='Optional fuel refill, cleaning, or damage charges.',
    )
    extra_charges_note = fields.Char(string='Extra Charges Description')
    auto_create_invoice = fields.Boolean(
        string='Auto-Create Customer Invoice',
        default=True,
        help='Automatically generate a draft customer invoice including any excess-distance fee.',
    )

    # Live preview fields
    preview_rental_days = fields.Integer(
        string='Total Rental Days',
        compute='_compute_preview',
    )
    preview_included_distance = fields.Float(
        string='Included Distance Allowance',
        compute='_compute_preview',
    )
    preview_distance_driven = fields.Float(
        string='Distance Driven',
        compute='_compute_preview',
    )
    preview_excess_distance = fields.Float(
        string='Excess Distance',
        compute='_compute_preview',
    )
    preview_excess_amount = fields.Monetary(
        string='Excess Distance Fee',
        compute='_compute_preview',
    )

    @api.depends(
        'rental_order_id',
        'actual_return_date',
        'return_odometer',
    )
    def _compute_preview(self):
        for wiz in self:
            order = wiz.rental_order_id
            if not order:
                wiz.preview_rental_days = 1
                wiz.preview_included_distance = 0.0
                wiz.preview_distance_driven = 0.0
                wiz.preview_excess_distance = 0.0
                wiz.preview_excess_amount = 0.0
                continue

            end_dt = wiz.actual_return_date or order.return_date
            if order.pickup_date and end_dt and end_dt > order.pickup_date:
                days = max(1, math.ceil((end_dt - order.pickup_date).total_seconds() / 86400.0))
            else:
                days = 1

            included = days * (order.included_distance_per_day or 0.0)
            driven = max(0.0, (wiz.return_odometer or 0.0) - (order.pickup_odometer or 0.0))
            excess = max(0.0, driven - included)

            wiz.preview_rental_days = days
            wiz.preview_included_distance = included
            wiz.preview_distance_driven = driven
            wiz.preview_excess_distance = excess
            wiz.preview_excess_amount = excess * (order.excess_distance_rate or 0.0)

    def action_confirm_return(self):
        self.ensure_one()
        if self.return_odometer < self.pickup_odometer:
            raise ValidationError(
                _('Return Odometer (%(ret)s) cannot be less than Pickup Odometer (%(pick)s).')
                % {'ret': self.return_odometer, 'pick': self.pickup_odometer}
            )
        if self.extra_charges_amount < 0:
            raise ValidationError(_('Extra charges cannot be negative.'))

        self.rental_order_id._complete_return(
            return_odometer=self.return_odometer,
            actual_return_date=self.actual_return_date,
            extra_charges_amount=self.extra_charges_amount,
            extra_charges_note=self.extra_charges_note,
            auto_create_invoice=self.auto_create_invoice,
        )
        return {'type': 'ir.actions.act_window_close'}
