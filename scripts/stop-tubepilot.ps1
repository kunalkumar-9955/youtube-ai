# TubePilot AI - Graceful Services Shutdown Utility (Windows 11)
$ErrorActionPreference = "Continue"

Write-Host "`n=======================================================" -ForegroundColor Cyan
Write-Host "         TUBEPILOT AI - GRACEFUL SHUTDOWN UTILITY      " -ForegroundColor Cyan
Write-Host "=======================================================" -ForegroundColor Cyan

# Terminate only python processes executing tubepilot celery or runserver
Write-Host "`n[Stopping TubePilot Python Services]..." -ForegroundColor Yellow
$pyProcs = Get-CimInstance Win32_Process -Filter "Name = 'python.exe'"
$stoppedCount = 0

foreach ($proc in $pyProcs) {
    $cmd = $proc.CommandLine
    if ($cmd -match "celery.*tubepilot" -or $cmd -match "manage\.py.*runserver" -or $cmd -match "start-redis-server\.py") {
        Write-Host "  Terminating PID $($proc.ProcessId): $($cmd.Substring(0, [math]::Min(70, $cmd.Length)))..." -ForegroundColor Cyan
        Stop-Process -Id $proc.ProcessId -Force -ErrorAction SilentlyContinue
        $stoppedCount++
    }
}

Write-Host "  Stopped $stoppedCount TubePilot background process(es)." -ForegroundColor Green

# Optional: Stop node dev server if running next-dev
Write-Host "`n[Checking Next.js Node Dev Server]..." -ForegroundColor Yellow
$nodeProcs = Get-CimInstance Win32_Process -Filter "Name = 'node.exe'"
foreach ($proc in $nodeProcs) {
    if ($proc.CommandLine -match "next.*dev") {
        Write-Host "  Terminating Next.js Dev Server PID $($proc.ProcessId)..." -ForegroundColor Cyan
        Stop-Process -Id $proc.ProcessId -Force -ErrorAction SilentlyContinue
    }
}

Write-Host "`n=======================================================" -ForegroundColor Cyan
Write-Host " Shutdown sequence complete. PostgreSQL database service left intact." -ForegroundColor Cyan
Write-Host "=======================================================`n" -ForegroundColor Cyan

