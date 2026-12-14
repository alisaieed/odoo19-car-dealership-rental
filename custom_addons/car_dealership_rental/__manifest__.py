{
    'name': 'Car Dealership & Rental ERP',
    'version': '19.0.1.0.0',
    'category': 'Sales/Fleet',
    'summary': 'Vehicle cost tracking, mileage-based rental pricing, dealership sales, and automated excess-distance billing',
    'description': """
Car Dealership & Rental ERP
===========================
Custom Odoo 19 Fleet and Sales application featuring:
- Dealership vehicle sales & inventory availability tracking
- Comprehensive vehicle cost ledger & profitability analytics (acquisition, services, contracts, fuel, detailing, repairs)
- Mileage-based rental pricing with daily rates, included distance allowances, and excess-distance rates
- Odometer-integrated checkout & return workflow with automated excess-distance billing on Sales Orders and Customer Invoices
    """,
    'author': 'Odoo Usecases',
    'license': 'LGPL-3',
    'depends': [
        'fleet',
        'sale_management',
        'account',
        'mail',
    ],
    'data': [
        'security/car_dealership_security.xml',
        'security/ir.model.access.csv',
        'data/ir_sequence_data.xml',
        'data/product_data.xml',
        'wizard/car_rental_return_wizard_views.xml',
        'views/car_vehicle_cost_views.xml',
        'views/car_rental_order_views.xml',
        'views/fleet_vehicle_views.xml',
        'views/sale_order_views.xml',
        'views/menus.xml',
    ],
    'application': True,
    'installable': True,
}
