# TubePilot AI - PostgreSQL Automated Backup Utility with Retention Policy
param(
    [string]$DbName = "tubepilot_db",
    [string]$DbHost = "127.0.0.1",
    [int]$Port = 5432,
    [string]$User = "postgres",
    [int]$RetentionCount = 7
)

$ErrorActionPreference = "Stop"

$pgDump = "C:\Program Files\PostgreSQL\18\bin\pg_dump.exe"
if (-not (Test-Path $pgDump)) {
    Write-Error "pg_dump not found at $pgDump"
    exit 1
}

$backupDir = Join-Path $PSScriptRoot "..\backups"
if (-not (Test-Path $backupDir)) {
    New-Item -ItemType Directory -Path $backupDir | Out-Null
}

$timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$dumpFile = Join-Path $backupDir "${DbName}_${timestamp}.sql"

Write-Host "[Backup] Exporting database '$DbName' to $dumpFile..." -ForegroundColor Cyan
& $pgDump -h $DbHost -p $Port -U $User -F p -b -f $dumpFile $DbName

if ($LASTEXITCODE -eq 0 -and (Test-Path $dumpFile)) {
    $size = (Get-Item $dumpFile).Length / 1KB
    Write-Host "[Backup] Successfully created backup ($([math]::Round($size, 2)) KB) at $dumpFile" -ForegroundColor Green

    # Retention Management: Keep the latest $RetentionCount backups, remove older ones
    $existingBackups = Get-ChildItem -Path $backupDir -Filter "${DbName}_*.sql" | Sort-Object CreationTime -Descending
    if ($existingBackups.Count -gt $RetentionCount) {
        $toDelete = $existingBackups | Select-Object -Skip $RetentionCount
        foreach ($old in $toDelete) {
            Write-Host "[Backup Rotation] Pruning old backup: $($old.Name)" -ForegroundColor DarkGray
            Remove-Item $old.FullName -Force
        }
    }
} else {
    Write-Error "[Backup] Database dump failed."
    exit 1
}
