param(
    [string]$Database = "odoo19_cdr_demo"
)

$OdooCore = "D:\MyProjects\odoo19-core"
$Python = "$OdooCore\.venv\Scripts\python.exe"
$OdooBin = "$OdooCore\odoo\odoo-bin"
$Config = "$PSScriptRoot\config\odoo.conf"

Write-Host "Ensuring database '$Database' has car_dealership_rental installed..."
& $Python $OdooBin -c $Config -d $Database -i car_dealership_rental --without-demo=all --stop-after-init
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

Write-Host "Seeding sample data into '$Database'..."
Get-Content "$PSScriptRoot\scripts\seed_demo_data.py" -Raw | & $Python $OdooBin shell -c $Config -d $Database --no-http
exit $LASTEXITCODE
