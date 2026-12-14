param(
    [string]$Database = "odoo19_test_cdr"
)

$OdooCore = "D:\MyProjects\odoo19-core"
& "$OdooCore\.venv\Scripts\python.exe" "$OdooCore\odoo\odoo-bin" -c "$PSScriptRoot\config\odoo.conf" -d $Database -u car_dealership_rental --stop-after-init --test-tags /car_dealership_rental --log-level=test
