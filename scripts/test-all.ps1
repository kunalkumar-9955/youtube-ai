# TubePilot AI - Phase 1 Master Verification Suite
$ErrorActionPreference = "Continue"

Write-Host "======================================================" -ForegroundColor Cyan
Write-Host "   TUBEPILOT AI - PHASE 1 COMPREHENSIVE TEST SUITE   " -ForegroundColor Cyan
Write-Host "======================================================" -ForegroundColor Cyan

$root = Resolve-Path (Join-Path $PSScriptRoot "..")
$failed = 0
$passed = 0

# --- 1. Secret & Git Security Check ---
Write-Host "`n[1/4] Git Security & Secrets Scan..." -ForegroundColor Yellow
$trackedEnv = git ls-files | Select-String "^\.env$"
if ($trackedEnv) {
    Write-Host "  FAILED: .env file is tracked by git!" -ForegroundColor Red
    $failed++
} else {
    Write-Host "  PASSED: .env files are securely gitignored." -ForegroundColor Green
    $passed++
}

# --- 2. Backend Automated Test Suite ---
Write-Host "`n[2/4] Backend Django Test Suite (Pytest)..." -ForegroundColor Yellow
Push-Location "$root\backend"
python -m pytest
if ($LASTEXITCODE -eq 0) {
    Write-Host "  PASSED: All backend unit & API tests succeeded." -ForegroundColor Green
    $passed++
} else {
    Write-Host "  FAILED: Backend tests failed." -ForegroundColor Red
    $failed++
}
Pop-Location

# --- 3. Frontend Type-Check & Production Build ---
Write-Host "`n[3/4] Frontend Next.js Production Build & Types..." -ForegroundColor Yellow
Push-Location "$root\frontend"
pnpm run build
if ($LASTEXITCODE -eq 0) {
    Write-Host "  PASSED: Frontend compiled and validated without error." -ForegroundColor Green
    $passed++
} else {
    Write-Host "  FAILED: Frontend build failed." -ForegroundColor Red
    $failed++
}
Pop-Location

# --- 4. Database Migrations & Status Check ---
Write-Host "`n[4/4] Database Model & Migration Consistency..." -ForegroundColor Yellow
Push-Location "$root\backend"
python manage.py makemigrations --check --dry-run
if ($LASTEXITCODE -eq 0) {
    Write-Host "  PASSED: Database schemas and migrations are fully in sync." -ForegroundColor Green
    $passed++
} else {
    Write-Host "  FAILED: Unmigrated database changes detected." -ForegroundColor Red
    $failed++
}
Pop-Location

Write-Host "`n======================================================" -ForegroundColor Cyan
$summaryColor = if ($failed -eq 0) { "Green" } else { "Red" }
Write-Host " Verification Summary: $passed PASSED, $failed FAILED" -ForegroundColor $summaryColor
Write-Host "======================================================" -ForegroundColor Cyan

exit $failed
