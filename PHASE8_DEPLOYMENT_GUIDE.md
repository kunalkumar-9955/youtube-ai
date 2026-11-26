# TubePilot AI — Phase 8 Production Deployment Guide
## Version 1.0 Release Operating Manual

---

## 1. System Requirements

- **OS:** Windows 11 (64-bit)
- **CPU:** 4+ Cores (Intel / AMD)
- **RAM:** 16 GB Minimum
- **GPU:** NVIDIA RTX (4 GB+ VRAM recommended for local AI models)
- **Disk:** 10 GB free space for database, models, and rendered media cache

---

## 2. Software Prerequisites

| Tool | Version | Verification Command | Notes |
| :--- | :--- | :--- | :--- |
| **Python** | 3.14.5 | `python --version` | Virtual environment recommended |
| **Node.js** | 24.x | `node --version` | Required for Next.js 15 frontend |
| **PostgreSQL**| 18.x | `psql --version` | Local database server on port 5432 |
| **Redis** | 7.x / Daemon | Tested via `scripts/start-redis-server.py` | Local TCP broker on port 6379 |
| **FFmpeg** | 7.x | `ffmpeg -version` | In system PATH for video assembly |
| **Ollama** | Latest | `ollama --version` | Local AI inference on port 11434 |

---

## 3. Step-by-Step Production Launch

### Step 1: Initialize Database & Run Migrations
```powershell
# In project root:
cd backend
python manage.py migrate
```

### Step 2: Start Local Redis TCP Broker
```powershell
python scripts/start-redis-server.py
```

### Step 3: Start Celery Worker Daemon
```powershell
cd backend
python -m celery -A tubepilot worker -l info -P solo --without-gossip --without-mingle
```

### Step 4: Start Django Backend API
```powershell
cd backend
python manage.py runserver 127.0.0.1:8000
```

### Step 5: Start Next.js Frontend Dashboard
```powershell
cd frontend
npm run start
# Or for development: npm run dev
```

---

## 4. Health & Verification Probes

Verify platform readiness using the built-in HTTP probes:
- **Liveness:** `GET http://127.0.0.1:8000/api/v1/health/liveness/` (Expect `status: UP`)
- **Readiness:** `GET http://127.0.0.1:8000/api/v1/health/readiness/` (Expect `status: READY`)
- **Service Registry:** `GET http://127.0.0.1:8000/api/v1/health/services/` (Reports PostgreSQL, Redis, Celery, FFmpeg, Ollama)

---

## 5. Routine Maintenance & Backups

### Create Database Backup
```powershell
powershell -ExecutionPolicy Bypass -File scripts/backup-db.ps1
```
Backups are archived in `backups/tubepilot_db_YYYYMMDD_HHMMSS.sql`.

### Restore Database
```powershell
powershell -ExecutionPolicy Bypass -File scripts/restore-db.ps1 -BackupFile backups\tubepilot_db_YYYYMMDD_HHMMSS.sql
```

### Verify Backup Integrity
```powershell
python scripts/verify-backup-restore.py
```
