# TubePilot AI - Local PostgreSQL Server Launcher
$ErrorActionPreference = "Stop"

$pgDataDir = Join-Path $PSScriptRoot "..\.data\postgres"
$pgCtl = "C:\Program Files\PostgreSQL\18\bin\pg_ctl.exe"
$logFile = Join-Path $pgDataDir "server.log"

if (-not (Test-Path $pgDataDir)) {
    Write-Host "[PostgreSQL] Cluster not found. Initializing first..." -ForegroundColor Yellow
    & "$PSScriptRoot\init-postgres.ps1"
}

Write-Host "[PostgreSQL] Starting PostgreSQL 18 server on port 5432..." -ForegroundColor Cyan
& $pgCtl -D $pgDataDir -l $logFile start

Start-Sleep -Seconds 2
& $pgCtl -D $pgDataDir status

