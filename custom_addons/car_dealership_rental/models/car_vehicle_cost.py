from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class CarVehicleCost(models.Model):
    _name = 'car.vehicle.cost'
    _description = 'Vehicle Cost Entry'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date desc, id desc'

    name = fields.Char(string='Description', required=True, tracking=True)
    vehicle_id = fields.Many2one(
        'fleet.vehicle',
        string='Vehicle',
        required=True,
        index=True,
        ondelete='cascade',
        tracking=True,
    )
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        related='vehicle_id.company_id',
        store=True,
        readonly=True,
    )
    currency_id = fields.Many2one(
        'res.currency',
        string='Currency',
        related='vehicle_id.currency_id',
        store=True,
        readonly=True,
    )
    date = fields.Date(
        string='Date',
        required=True,
        default=fields.Date.context_today,
        tracking=True,
    )
    category = fields.Selection(
        [
            ('acquisition', 'Acquisition / Prep'),
            ('maintenance', 'Maintenance & Repair'),
            ('fuel', 'Fuel / Charging'),
            ('insurance', 'Insurance'),
            ('detailing', 'Detailing & Cleaning'),
            ('registration', 'Registration & Tax'),
            ('damage_repair', 'Rental Damage Repair'),
            ('other', 'Other'),
        ],
        string='Cost Category',
        required=True,
        default='maintenance',
        tracking=True,
    )
    amount = fields.Monetary(string='Amount', required=True, tracking=True)
    vendor_id = fields.Many2one('res.partner', string='Vendor')
    odometer_value = fields.Float(string='Odometer Reading')
    odometer_unit = fields.Selection(
        related='vehicle_id.odometer_unit',
        string='Unit',
        readonly=True,
    )
    rental_order_id = fields.Many2one(
        'car.rental.order',
        string='Related Rental',
        ondelete='set null',
        help='Optional link if this cost was incurred during a specific rental.',
    )
    state = fields.Selection(
        [
            ('draft', 'Draft'),
            ('confirmed', 'Confirmed'),
            ('cancelled', 'Cancelled'),
        ],
        string='Status',
        default='confirmed',
        required=True,
        tracking=True,
    )
    notes = fields.Text(string='Notes')

    @api.constrains('amount')
    def _check_amount(self):
        for record in self:
            if record.amount < 0:
                raise ValidationError(_('Vehicle cost amount cannot be negative.'))

    @api.onchange('vehicle_id')
    def _onchange_vehicle_id(self):
        if self.vehicle_id and not self.odometer_value:
            self.odometer_value = self.vehicle_id.odometer

    def action_confirm(self):
        self.write({'state': 'confirmed'})

    def action_cancel(self):
        self.write({'state': 'cancelled'})

    def action_reset_draft(self):
        self.write({'state': 'draft'})
