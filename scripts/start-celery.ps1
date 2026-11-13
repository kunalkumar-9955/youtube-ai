# TubePilot AI - Celery Asynchronous Worker Launcher
$ErrorActionPreference = "Stop"
$root = Resolve-Path (Join-Path $PSScriptRoot "..")

Write-Host "[Celery] Starting Celery worker on Windows with solo execution pool..." -ForegroundColor Cyan
Set-Location "$root\backend"
python -m celery -A tubepilot worker -l info -P solo --concurrency=1

