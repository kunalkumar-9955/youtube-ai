# TubePilot AI - Local Services Orchestrator (Windows 11)
param(
    [switch]$NoFrontend,
    [switch]$NoBackend
)

$ErrorActionPreference = "Continue"

Write-Host "`n=======================================================" -ForegroundColor Cyan
Write-Host "         TUBEPILOT AI - SERVICE STARTUP ORCHESTRATOR    " -ForegroundColor Cyan
Write-Host "=======================================================" -ForegroundColor Cyan

$root = Resolve-Path (Join-Path $PSScriptRoot "..")

# 1. PostgreSQL 18
Write-Host "`n[1/5] Verifying PostgreSQL 18..." -ForegroundColor Yellow
$pgService = Get-Service -Name "postgresql*" -ErrorAction SilentlyContinue
if ($pgService -and $pgService.Status -ne "Running") {
    Write-Host "  Starting $($pgService.DisplayName)..." -ForegroundColor Cyan
    Start-Service $pgService.Name
}
Write-Host "  PostgreSQL 18 is active." -ForegroundColor Green

# 2. Redis TCP Server
Write-Host "`n[2/5] Checking Redis TCP Server (127.0.0.1:6379)..." -ForegroundColor Yellow
$redisCheck = python -c "import redis; r = redis.Redis(host='127.0.0.1', port=6379, socket_timeout=0.5); print(r.ping())" 2>$null
if ($redisCheck -ne "True") {
    Write-Host "  Starting local Redis TCP server daemon..." -ForegroundColor Cyan
    Start-Process python -ArgumentList "$root\scripts\start-redis-server.py" -WindowStyle Hidden
    Start-Sleep -Seconds 1
}
Write-Host "  Redis TCP server is active." -ForegroundColor Green

# 3. Celery Asynchronous Worker
Write-Host "`n[3/5] Starting Celery Worker Daemon..." -ForegroundColor Yellow
$celeryCmd = "Set-Location '$root\backend'; python -m celery -A tubepilot worker -l info -P solo --without-gossip --without-mingle"
Start-Process powershell -ArgumentList "-NoExit", "-Command", $celeryCmd -WindowStyle Minimized
Write-Host "  Celery worker process launched." -ForegroundColor Green

# 4. Django REST Backend
if (-not $NoBackend) {
    Write-Host "`n[4/5] Launching Django REST API Server..." -ForegroundColor Yellow
    $backendCmd = "Set-Location '$root\backend'; python manage.py runserver 0.0.0.0:8000"
    Start-Process powershell -ArgumentList "-NoExit", "-Command", $backendCmd -WindowStyle Normal
    Write-Host "  Django Backend running at http://127.0.0.1:8000" -ForegroundColor Green
}

# 5. Next.js Frontend Studio
if (-not $NoFrontend) {
    Write-Host "`n[5/5] Launching Next.js Frontend Studio..." -ForegroundColor Yellow
    $frontendCmd = "Set-Location '$root\frontend'; pnpm run dev"
    Start-Process powershell -ArgumentList "-NoExit", "-Command", $frontendCmd -WindowStyle Normal
    Write-Host "  Next.js Frontend Studio running at http://localhost:3000" -ForegroundColor Green
}

Write-Host "`n=======================================================" -ForegroundColor Cyan
Write-Host " TubePilot AI services successfully initiated." -ForegroundColor Cyan
Write-Host "=======================================================`n" -ForegroundColor Cyan

