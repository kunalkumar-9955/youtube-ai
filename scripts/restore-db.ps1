# TubePilot AI - PostgreSQL Restore Utility
param(
    [Parameter(Mandatory=$true)]
    [string]$BackupFile,
    [string]$DbName = "tubepilot_db",
    [string]$DbHost = "127.0.0.1",
    [int]$Port = 5432,
    [string]$User = "postgres"
)

$ErrorActionPreference = "Stop"

$psql = "C:\Program Files\PostgreSQL\18\bin\psql.exe"
if (-not (Test-Path $psql)) {
    Write-Error "psql not found at $psql"
    exit 1
}

if (-not (Test-Path $BackupFile)) {
    Write-Error "Backup file not found: $BackupFile"
    exit 1
}

Write-Host "[Restore] Restoring database '$DbName' from $BackupFile..." -ForegroundColor Yellow
& $psql -h $DbHost -p $Port -U $User -d $DbName -f $BackupFile

if ($LASTEXITCODE -eq 0) {
    Write-Host "[Restore] Database restore completed successfully." -ForegroundColor Green
} else {
    Write-Error "[Restore] Restore encountered errors."
    exit 1
}
