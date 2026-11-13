# TubePilot AI - Start Full-Stack Development Environment
Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host " Starting TubePilot AI Development Environment (Phase 1) " -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

$root = Resolve-Path (Join-Path $PSScriptRoot "..")

Write-Host "`n[1/2] Starting Django REST Backend on http://127.0.0.1:8000..." -ForegroundColor Green
$backendProcess = Start-Process -FilePath "python" -ArgumentList "manage.py runserver 127.0.0.1:8000" -WorkingDirectory "$root\backend" -PassThru

Start-Sleep -Seconds 2

Write-Host "`n[2/2] Starting Next.js Frontend on http://127.0.0.1:3000..." -ForegroundColor Green
$frontendProcess = Start-Process -FilePath "pnpm" -ArgumentList "dev" -WorkingDirectory "$root\frontend" -PassThru

Write-Host "`nBoth services are starting!" -ForegroundColor Cyan
Write-Host "  Frontend Dashboard : http://127.0.0.1:3000" -ForegroundColor White
Write-Host "  Backend Health API : http://127.0.0.1:8000/api/v1/health/" -ForegroundColor White
Write-Host "  Backend Admin      : http://127.0.0.1:8000/admin/" -ForegroundColor White
Write-Host "`nPress Ctrl+C to terminate services."

try {
    Wait-Process -Id $backendProcess.Id, $frontendProcess.Id
} finally {
    Stop-Process -Id $backendProcess.Id -ErrorAction SilentlyContinue
    Stop-Process -Id $frontendProcess.Id -ErrorAction SilentlyContinue
}

