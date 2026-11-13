# TubePilot AI - Stop Local PostgreSQL Server
$pgDataDir = Join-Path $PSScriptRoot "..\.data\postgres"
$pgCtl = "C:\Program Files\PostgreSQL\18\bin\pg_ctl.exe"

if (Test-Path $pgDataDir) {
    Write-Host "[PostgreSQL] Stopping PostgreSQL server..." -ForegroundColor Yellow
    & $pgCtl -D $pgDataDir stop -m fast
} else {
    Write-Host "[PostgreSQL] No local cluster directory found."
}

