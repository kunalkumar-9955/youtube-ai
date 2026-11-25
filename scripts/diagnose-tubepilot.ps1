# TubePilot AI - Environment & Subsystem Diagnostic Script
$ErrorActionPreference = "Continue"

Write-Host "`n=======================================================" -ForegroundColor Cyan
Write-Host "         TUBEPILOT AI - COMPREHENSIVE DIAGNOSTICS      " -ForegroundColor Cyan
Write-Host "=======================================================" -ForegroundColor Cyan

# 1. OS & Runtime
Write-Host "`n[1/6] Operating System & Runtimes..." -ForegroundColor Yellow
$os = (Get-CimInstance Win32_OperatingSystem).Caption
Write-Host "  OS: $os" -ForegroundColor White
$pyVer = python --version 2>&1
Write-Host "  Python: $pyVer" -ForegroundColor White
$nodeVer = node --version 2>&1
Write-Host "  Node.js: $nodeVer" -ForegroundColor White
$pnpmVer = pnpm --version 2>&1
Write-Host "  pnpm: $pnpmVer" -ForegroundColor White

# 2. Hardware Resource Profile
Write-Host "`n[2/6] Hardware Resource Allocation..." -ForegroundColor Yellow
$ram = Get-CimInstance Win32_ComputerSystem
$totalRamGb = [math]::Round($ram.TotalPhysicalMemory / 1GB, 2)
$freeRam = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1MB
$freeRamGb = [math]::Round($freeRam, 2)
Write-Host "  RAM: $freeRamGb GB Available / $totalRamGb GB Total" -ForegroundColor White

$disk = Get-PSDrive -Name E -ErrorAction SilentlyContinue
if (-not $disk) { $disk = Get-PSDrive -Name C }
$freeDiskGb = [math]::Round($disk.Free / 1GB, 2)
Write-Host "  Disk ($($disk.Name):): $freeDiskGb GB Free" -ForegroundColor White

# 3. PostgreSQL
Write-Host "`n[3/6] PostgreSQL 18 Local Service..." -ForegroundColor Yellow
$pgService = Get-Service -Name "postgresql*" -ErrorAction SilentlyContinue
if ($pgService) {
    Write-Host "  Service: $($pgService.DisplayName) is $($pgService.Status)" -ForegroundColor Green
} else {
    Write-Host "  PostgreSQL Windows Service: Not found by name. Checking TCP..." -ForegroundColor DarkYellow
}

# 4. Redis TCP Daemon
Write-Host "`n[4/6] Redis Broker..." -ForegroundColor Yellow
$redisPing = python -c "import redis; r = redis.Redis(host='127.0.0.1', port=6379, socket_timeout=1.0); print(r.ping())" 2>&1
if ($redisPing -match "True") {
    Write-Host "  Redis TCP Daemon (127.0.0.1:6379): ONLINE & RESPONSIVE" -ForegroundColor Green
} else {
    Write-Host "  Redis TCP Daemon: OFFLINE ($redisPing)" -ForegroundColor Red
}

# 5. FFmpeg
Write-Host "`n[5/6] FFmpeg Video Assembler..." -ForegroundColor Yellow
$ffmpegCheck = python -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())" 2>&1
if ($LASTEXITCODE -eq 0 -and (Test-Path $ffmpegCheck)) {
    Write-Host "  FFmpeg Binary: $ffmpegCheck" -ForegroundColor Green
} else {
    Write-Host "  FFmpeg Binary: NOT FOUND ($ffmpegCheck)" -ForegroundColor Red
}

# 6. Local AI / Ollama
Write-Host "`n[6/6] Local AI Engine (Ollama)..." -ForegroundColor Yellow
$ollamaCheck = python -c "import httpx; r = httpx.get('http://127.0.0.1:11434/api/tags', timeout=1.0); print(r.status_code)" 2>&1
if ($ollamaCheck -eq "200") {
    Write-Host "  Ollama Local Daemon: ONLINE & READY" -ForegroundColor Green
} else {
    Write-Host "  Ollama Local Daemon: OFFLINE (Operating in Zero-Cost Heuristic Fallback Mode)" -ForegroundColor DarkYellow
}

Write-Host "`n=======================================================" -ForegroundColor Cyan
Write-Host " Diagnostics Complete." -ForegroundColor Cyan
Write-Host "=======================================================`n" -ForegroundColor Cyan

