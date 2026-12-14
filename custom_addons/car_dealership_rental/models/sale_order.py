from odoo import api, fields, models, _


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    rental_order_id = fields.Many2one(
        'car.rental.order',
        string='Rental Order',
        copy=False,
        readonly=True,
    )
    dealership_vehicle_id = fields.Many2one(
        'fleet.vehicle',
        string='Dealership Vehicle',
        domain="[('usage_type', 'in', ('dealership', 'both')), ('availability_status', '!=', 'sold')]",
        copy=False,
        help='Vehicle being sold directly through the dealership.',
    )

    def action_confirm(self):
        res = super().action_confirm()
        for order in self:
            if order.dealership_vehicle_id and order.dealership_vehicle_id.availability_status != 'sold':
                order.dealership_vehicle_id.write(
                    {
                        'availability_status': 'sold',
                        'driver_id': order.partner_id.id,
                    }
                )
                order.dealership_vehicle_id.message_post(
                    body=_('Vehicle sold via Dealership Sales Order %s to %s.')
                    % (order.name, order.partner_id.name)
                )
        return res

    def action_view_rental_order(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Rental Order'),
            'res_model': 'car.rental.order',
            'res_id': self.rental_order_id.id,
            'view_mode': 'form',
        }


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    vehicle_id = fields.Many2one(
        'fleet.vehicle',
        string='Vehicle',
        copy=False,
    )
    is_excess_distance_line = fields.Boolean(
        string='Excess Distance Charge',
        default=False,
        copy=False,
    )
