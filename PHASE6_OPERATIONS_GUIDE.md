# TUBEPILOT AI — PHASE 6 OPERATIONS GUIDE
## Production Reliability, Runbooks & SaaS System Administration

**Platform:** TubePilot AI (`E:\Youtube AI`)  
**Operating Environment:** Windows 11 (64-bit)  
**Hardware Profile:** 16 GB RAM, NVIDIA RTX 4050 Laptop GPU (6 GB VRAM), 256 GB SSD  
**Architecture:** Django 6 REST Backend, Next.js 15 Frontend Studio, PostgreSQL 18.0.6, Redis 7 (TCP 127.0.0.1:6379), Celery 5.4 Async Worker, Local Ollama (`qwen2.5:3b`) / Fallback AI Engine, FFmpeg.  

---

## 1. System Architecture Overview

```
                      +------------------------------------------+
                      |         Next.js 15 Frontend Studio       |
                      |   (Port 3000 / Static + Dynamic Routes)   |
                      |   /system/operations  |  /community ...  |
                      +------------------------------------------+
                                           | REST API (JWT + RBAC + Tenant Scoping)
                      +--------------------v---------------------+
                      |         Django 6.0 REST Backend          |
                      |          (Port 8000 / REST API)          |
                      |  Throttling | Health Probes | Task Guard |
                      +------------------------------------------+
                        /              |              \
       PostgreSQL 18   /       Redis 7 |       Celery  \      Local Ollama / Fallback
   (Port 5432 / 49 Tables)   (Port 6379)    (Worker Pool)  (Port 11434 / qwen2.5:3b)
```

---

## 2. Local Startup & Shutdown Runbook

Unified PowerShell orchestration scripts are located in `scripts/`:

### Service Startup
To launch the complete TubePilot AI ecosystem:
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start-tubepilot.ps1
```
*Capabilities:*
- Verifies PostgreSQL 18 Windows service is active.
- Starts Redis TCP daemon on `127.0.0.1:6379` if not already running.
- Launches Celery worker daemon (`tubepilot worker -l info -P solo`).
- Starts Django API server at `http://127.0.0.1:8000`.
- Launches Next.js dev server at `http://localhost:3000`.

### Service Status Probe
To check real-time port bindings and process health:
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\status-tubepilot.ps1
```
Outputs live status table for:
- PostgreSQL 18 (`127.0.0.1:5432`)
- Redis TCP Server (`127.0.0.1:6379`)
- Django REST API (`127.0.0.1:8000`)
- Next.js Studio (`127.0.0.1:3000`)
- Ollama Daemon (`127.0.0.1:11434`)
- NVIDIA GPU VRAM and Utilization

### Diagnostics Utility
To inspect runtime dependencies, disk allocations, and binary paths:
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\diagnose-tubepilot.ps1
```

### Graceful Service Shutdown
To terminate only TubePilot-owned background workers and processes without disturbing system services:
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\stop-tubepilot.ps1
```

---

## 3. Observability & Health Endpoints

| Endpoint | Method | Scope | Description |
|:---|:---:|:---:|:---|
| `/api/health/live/` | `GET` | Public | Kubernetes/Container liveness probe. Verifies backend process is alive. Zero external dependencies. |
| `/api/health/ready/` | `GET` | Public | Readiness probe. Validates PostgreSQL connectivity and storage write permissions. |
| `/api/health/services/` | `GET` | Public | Real-time health diagnostic registry across all 11 subsystems (PostgreSQL, Redis, Celery, Ollama, AI Model, YouTube API, OAuth, FFmpeg, Storage, Notifications, Scheduler). |
| `/api/v1/health/resources/` | `GET` | Public | Live CPU, RAM, Disk, and NVIDIA GPU/VRAM hardware metrics. |
| `/api/v1/core/tasks/` | `GET` | Authenticated | Lists async task executions with status and retry counters. |
| `/api/v1/core/tasks/recover/` | `POST` | Authenticated | Scans for stuck tasks and safely marks abandoned tasks as `TIMEOUT`. Protects publishing tasks with `SAFETY LOCKOUT`. |
| `/api/v1/core/incidents/` | `GET/POST` | Authenticated | Lists, creates, acknowledges, and resolves system incidents. |

---

## 4. Task Execution & Failure Recovery

### Task Lifecycle States
`PENDING` → `QUEUED` → `RUNNING` → `COMPLETED`  
In failure scenarios:  
- **Transient Failures (Timeouts, Network Glitches):** Status shifts to `RETRYING` with exponential backoff (`60s * 2^retries`).
- **Permanent Failures (Validation, Auth, Missing Records):** Immediately fails as `FAILED` without retrying.
- **Worker Crash / Abandoned Tasks:** Detected by `TaskRecoveryService` when running without heartbeat > 45 minutes; transitioned to `TIMEOUT`.
- **Publishing Safety Lockout:** Any publishing or public posting task that times out is locked out (`is_stuck=True`, `status=FAILED`) to prevent accidental double-posting.

---

## 5. Hardware Awareness & Admission Control

The local system enforces fair resource management:
- **Video Assembly (FFmpeg):** Requires at least **1.5 GB available RAM**, RAM utilization < 92%, and free disk space > 3.0 GB before starting.
- **AI Model Inference:** Requires at least **1.0 GB available RAM**.
- **GPU Fallback:** If `nvidia-smi` is not present, queries fall back gracefully without interrupting operations.

---

## 6. Backup & Disaster Recovery Runbook

### Automated Backup Execution
To create a timestamped backup with retention rotation (retains latest 7 backups):
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\backup-db.ps1
```
Backups are placed in `backups/tubepilot_db_YYYYMMDD_HHMMSS.sql`.

### Isolated Restore Verification
To verify backup integrity into an isolated sandbox database without touching production:
```powershell
python scripts\verify-backup-restore.py
```
This script dumps the database, creates `tubepilot_restore_test`, restores the SQL dump, compares all table schemas and record counts, and cleans up the temporary database.
