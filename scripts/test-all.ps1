# TubePilot AI - Comprehensive Verification Suite (Phase 2.1 Hardened)
$ErrorActionPreference = "Continue"

Write-Host "======================================================" -ForegroundColor Cyan
Write-Host "   TUBEPILOT AI - MASTER VERIFICATION SUITE (v2.1)    " -ForegroundColor Cyan
Write-Host "======================================================" -ForegroundColor Cyan

$root = Resolve-Path (Join-Path $PSScriptRoot "..")
$failed = 0
$passed = 0

# --- 1. Git Security, .env & Secret Scan ---
Write-Host "`n[1/7] Deep Git Secrets & Credential Exposure Scan..." -ForegroundColor Yellow
$trackedEnv = git ls-files | Select-String "^\.env$"
if ($trackedEnv) {
    Write-Host "  FAILED: .env file is tracked by git!" -ForegroundColor Red
    $failed++
} else {
    python "$root\scripts\scan-git-secrets.py"
    if ($LASTEXITCODE -eq 0) {
        Write-Host "  PASSED: Zero credentials or private keys exposed in repository." -ForegroundColor Green
        $passed++
    } else {
        Write-Host "  FAILED: Potential secret exposures detected." -ForegroundColor Red
        $failed++
    }
}

# --- 2. Backend Automated Test Suite ---
Write-Host "`n[2/7] Backend Django, Multi-Tenant Security & Video Hash Binding (Pytest)..." -ForegroundColor Yellow
Push-Location "$root\backend"
python -m pytest
if ($LASTEXITCODE -eq 0) {
    Write-Host "  PASSED: All backend unit, multi-tenant & video security tests succeeded." -ForegroundColor Green
    $passed++
} else {
    Write-Host "  FAILED: Backend tests failed." -ForegroundColor Red
    $failed++
}
Pop-Location

# --- 3. Celery & Redis Asynchronous Worker Audit ---
Write-Host "`n[3/7] Celery & Redis Async Execution Audit..." -ForegroundColor Yellow
python "$root\scripts\verify-celery-redis.py"
if ($LASTEXITCODE -eq 0) {
    Write-Host "  PASSED: Redis commands, async dispatch, and queue recovery verified." -ForegroundColor Green
    $passed++
} else {
    Write-Host "  FAILED: Celery/Redis verification failed." -ForegroundColor Red
    $failed++
}

# --- 4. YouTube Research API & Fallback Test ---
Write-Host "`n[4/7] YouTube Research Service & Fallback Integrity Check..." -ForegroundColor Yellow
$backendPath = (Join-Path $root "backend").Replace('\', '/')
python -c "
import os, sys, django
sys.path.insert(0, '$backendPath')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'tubepilot.settings')
django.setup()
from apps.research.services.youtube_service import YouTubeResearchService
yt = YouTubeResearchService()
res = yt.search_topic_videos('DevOps Automation')
assert res['is_real_data'] is False, 'Must not claim heuristic data is real!'
assert res['data_origin'] == 'HEURISTIC_ESTIMATION'
print('  YouTube fallback mode correctly identifies offline status and does not fabricate metrics.')
"
if ($LASTEXITCODE -eq 0) {
    Write-Host "  PASSED: YouTube research fallback verified." -ForegroundColor Green
    $passed++
} else {
    Write-Host "  FAILED: YouTube research service verification failed." -ForegroundColor Red
    $failed++
}

# --- 5. Frontend Next.js Production Build & Types ---
Write-Host "`n[5/7] Frontend Next.js Production Build & Types..." -ForegroundColor Yellow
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

# --- 6. Database Model & Migration Consistency ---
Write-Host "`n[6/7] Database Model & Migration Consistency..." -ForegroundColor Yellow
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

# --- 7. PostgreSQL Backup & Restore Test ---
Write-Host "`n[7/7] PostgreSQL Backup & Isolated Restore Test..." -ForegroundColor Yellow
python "$root\scripts\verify-backup-restore.py"
if ($LASTEXITCODE -eq 0) {
    Write-Host "  PASSED: PostgreSQL backup created, restored to test DB, verified and cleaned up." -ForegroundColor Green
    $passed++
} else {
    Write-Host "  FAILED: PostgreSQL backup restore test failed." -ForegroundColor Red
    $failed++
}

Write-Host "`n======================================================" -ForegroundColor Cyan
$summaryColor = if ($failed -eq 0) { "Green" } else { "Red" }
Write-Host " Master Verification Summary: $passed PASSED, $failed FAILED" -ForegroundColor $summaryColor
Write-Host "======================================================" -ForegroundColor Cyan

exit $failed
