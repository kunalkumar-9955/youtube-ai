# TubePilot AI - Local PostgreSQL Cluster Initializer
$ErrorActionPreference = "Stop"

$pgDataDir = Join-Path $PSScriptRoot "..\.data\postgres"
$pgInitDb = "C:\Program Files\PostgreSQL\18\bin\initdb.exe"

if (-not (Test-Path $pgInitDb)) {
    Write-Warning "PostgreSQL 18 initdb not found at $pgInitDb. Please verify your PostgreSQL installation."
    exit 1
}

if (Test-Path $pgDataDir) {
    Write-Host "[PostgreSQL] Cluster already initialized at $pgDataDir" -ForegroundColor Green
    exit 0
}

Write-Host "[PostgreSQL] Initializing local database cluster in $pgDataDir..." -ForegroundColor Cyan
New-Item -ItemType Directory -Force -Path $pgDataDir | Out-Null
& $pgInitDb -U postgres -A trust -D $pgDataDir

Write-Host "[PostgreSQL] Cluster initialized successfully with trust auth." -ForegroundColor Green

