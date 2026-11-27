# TubePilot AI — Final Operator Setup Guide
## Version 1.0.0 Production Operations Manual

**Platform:** TubePilot AI — Autonomous YouTube Management Platform  
**Target Environment:** Windows 11 (64-bit)  
**Hardware Profile:** Multi-Core x86 CPU, 16 GB RAM, Optional NVIDIA RTX GPU (4+ GB VRAM)  
**Permanent Cost:** ₹0 (No paid API subscriptions or SaaS dependencies required)  

---

## 1. Windows Environment Prerequisites

Verify that the following runtimes and tools are installed and present in system PATH:

| Requirement | Supported Version | Verification Command | Notes |
| :--- | :--- | :--- | :--- |
| **Python** | 3.14.5 (or 3.11–3.14) | `python --version` | Installed at `C:\Python314\python.exe` |
| **Node.js** | 24.16.0 (or 20+ LTS) | `node -v` | Installed at `C:\Program Files\nodejs\node.exe` |
| **PostgreSQL** | 18.x (or 16+) | `& 'C:\Program Files\PostgreSQL\18\bin\psql.exe' --version` | Local PostgreSQL service on port 5432 |
| **FFmpeg** | 9.0.2-essentials | Handled automatically via `imageio_ffmpeg` | Bundled in virtualenv / Python site-packages |
| **Git** | 2.40+ | `git --version` | Required for version control |

---

## 2. PostgreSQL Startup & Database Configuration

TubePilot AI uses PostgreSQL as its primary multi-tenant relational store.

### Service Startup:
Ensure the PostgreSQL Windows service is running:
```powershell
# Check service status
Get-Service -Name postgresql*

# If stopped, start via PowerShell as Administrator:
Start-Service postgresql-x64-18
# Or via helper script:
powershell -ExecutionPolicy Bypass -File scripts\start-postgres.ps1
```

### Database Initialization & Migrations:
```powershell
cd E:\Youtube AI\backend

# Run schema migrations (creates all 57 multi-tenant tables):
python manage.py migrate

# Optional: Create system superuser:
python manage.py createsuperuser
```

---

## 3. Local Redis TCP Broker & Celery Worker Startup

TubePilot AI includes a pure-Python in-memory Redis TCP wire protocol emulator (`fakeredis.TcpFakeServer`), eliminating any need for WSL, Docker, or paid cloud Redis instances during local development and testing.

> [!NOTE]
> `fakeredis.TcpFakeServer` is an **in-memory emulator**, NOT a genuine Redis 7 production daemon. It holds queues and cache in RAM and lacks RDB snapshots, AOF journaling, or restart recovery. For production deployments requiring persistence across machine reboots, install genuine Redis 7 via WSL2 (`sudo apt install redis-server`), Memurai for Windows (`https://www.memurai.com/`), or Docker (`docker run -d -p 6379:6379 redis:7-alpine redis-server --appendonly yes`).

### Step 3.1: Start Redis Broker Daemon (Port 6379)
Open Terminal 1:
```powershell
cd E:\Youtube AI
python scripts\start-redis-server.py
```
*Expected Output:* `[Redis] TubePilot Redis Server listening on 127.0.0.1:6379...`

### Step 3.2: Start Celery Solo Worker Daemon
Open Terminal 2:
```powershell
cd E:\Youtube AI\backend
python -m celery -A tubepilot worker -l info -P solo --without-gossip --without-mingle
```
```
*Expected Output:*
```text
Connected to redis://127.0.0.1:6379/0
celery@HOSTNAME ready.
```
*(Note: `-P solo` pool is mandatory on Windows to prevent Win32 multiprocessing deadlocks).*

---

## 4. Ollama Local AI Installation & Model Download

### Step 4.1: Install Ollama
Download and run the official Windows installer:
- Official Installer: [https://ollama.com/download/OllamaSetup.exe](https://ollama.com/download/OllamaSetup.exe)
- Or run the automated script (requires elevation):
  ```powershell
  powershell -ExecutionPolicy Bypass -File scripts\install-ollama.ps1
  ```

### Step 4.2: Pull Configured Model (`qwen2.5:3b`)
```powershell
ollama run qwen2.5:3b
```
*Hardware note:* `qwen2.5:3b` operates on pure CPU (8–15 tokens/sec) or with NVIDIA CUDA acceleration (40–80+ tokens/sec).

---

## 5. Actual Model Connectivity Verification

Once Ollama is running, verify that the local HTTP API endpoint responds:
```powershell
# Verify available models via PowerShell:
Invoke-RestMethod -Uri http://127.0.0.1:11434/api/tags

# Or via Python:
python -c "import httpx; print(httpx.get('http://127.0.0.1:11434/api/tags').json())"
```
When `qwen2.5:3b` appears in the `models` list, TubePilot AI will automatically switch from `FallbackAIProvider` to live `OllamaProvider`.

---

## 6. Django Backend Startup

Open Terminal 3:
```powershell
cd E:\Youtube AI\backend
python manage.py runserver 127.0.0.1:8000
```
- API Root: `http://127.0.0.1:8000/api/v1/`
- Health Probe: `http://127.0.0.1:8000/api/v1/health/liveness/`
- Admin Console: `http://127.0.0.1:8000/admin/`

---

## 7. Next.js Frontend Dashboard Startup

Open Terminal 4:
```powershell
cd E:\Youtube AI\frontend

# Production build and run:
npm run build
npm run start

# Or for development with live reload:
npm run dev
```
- Web Dashboard: `http://localhost:3000`
- Operator Login: `http://localhost:3000/login`
- Workspace Registration: `http://localhost:3000/register`

---

## 8. Google Cloud OAuth Setup (YouTube Integration)

To connect real YouTube channels and upload videos, configure Google Cloud OAuth credentials:

### Step 8.1: Create Google Cloud Project
1. Go to [Google Cloud Console](https://console.cloud.google.com/).
2. Create a new project named `TubePilot AI`.
3. Enable APIs:
   - **YouTube Data API v3**
   - **YouTube Analytics API**
4. Configure **OAuth Consent Screen**:
   - User Type: External (or Internal if Google Workspace).
   - Scopes:
     - `https://www.googleapis.com/auth/youtube.readonly`
     - `https://www.googleapis.com/auth/youtube.upload`
     - `https://www.googleapis.com/auth/yt-analytics.readonly`
     - `https://www.googleapis.com/auth/userinfo.email`
   - Test Users: Add your channel owner email.

### Step 8.2: Create OAuth 2.0 Client Credentials
1. Go to **Credentials** $\rightarrow$ **Create Credentials** $\rightarrow$ **OAuth client ID**.
2. Application type: **Web application**.
3. Name: `TubePilot Web Client`.
4. Authorized Redirect URIs:
   - `http://localhost:3000/channels/oauth/callback`
   - `http://127.0.0.1:8000/api/v1/channels/oauth/callback/`
5. Copy **Client ID** and **Client Secret**.

### Step 8.3: Populate Environment Settings
Edit `E:\Youtube AI\backend\.env`:
```ini
GOOGLE_OAUTH_CLIENT_ID=your-client-id.apps.googleusercontent.com
GOOGLE_OAUTH_CLIENT_SECRET=GOCSPX-your-client-secret
```
Restart Django backend. TubePilot AI will now display `status: ready` on the OAuth status endpoint.

---

## 9. YouTube API Enablement & Quota Buckets

### Quota Structure (Official Google Specifications):
Google Cloud Console manages YouTube Data API v3 quotas using separate daily buckets:
- **`videos.insert` (Uploading video file):** **100 calls per day** (dedicated upload bucket).
- **`search.list` (Keyword/competitor search):** **100 calls per day** (dedicated search bucket).
- **Other Read & Write Endpoints:** **10,000 units per day combined pool** (`channels.list`, `videos.list` consume 1 unit each; comment threads consume 50 units each).
- **`youtubeAnalytics.reports.query`:** Operates under a separate Analytics requests quota.

> [!IMPORTANT]
> **Check Actual Project Limits in Google Cloud Console:** Operators must inspect their specific project limits at `https://console.cloud.google.com/apis/api/youtube.googleapis.com/quotas` because Google assigns and adjusts quotas based on project verification status, account age, and quota extension requests. Do not assume default limits apply to all accounts.

---

## 10. Safe Private / Unlisted Upload Test Procedure

To verify live upload functionality without risking unintended public exposure:

1. **Verify Target Visibility:** Always set `target_visibility = 'PRIVATE'` or `'UNLISTED'`.
2. **Mandatory Human Sign-off:**
   - In Dashboard $\rightarrow$ Video Studio, click **Review & Approve**.
   - Confirm draft title, script version, and generated video cut.
   - Click **Approve Publication**.
3. **Dispatch Upload:**
   - In Publishing Calendar, trigger dispatch.
   - The system re-hashes the video file (`calculate_file_sha256`), verifies exact match with `VideoDraft.video_file_hash`, and streams chunks via resumable upload.
4. **Inspect Destination Channel:** Verify in YouTube Studio that the video appeared under **Content** with visibility **Private**.
5. **Absolute Invariant:** TubePilot AI will **never** automatically set a video to Public without explicit affirmative operator confirmation.

---

## 11. Offline Speech Fallback Procedure

- **Online Mode (Default):** Uses `EdgeTTSEngine` connecting over WebSocket to Microsoft Azure Cognitive Speech endpoints (`hi-IN-MadhurNeural`, `en-US-ChristopherNeural`).
- **Offline / Air-Gapped Mode:** If the host machine is disconnected from the internet or EdgeTTS encounters network timeouts, TubePilot AI automatically switches to `OfflineFallbackAudioEngine`.
- **Manual Override:** To force pure local offline audio in tests, instantiate:
  ```python
  from apps.media_engine.audio.factory import get_audio_engine
  engine = get_audio_engine(language='en', force_offline=True)
  ```
  Generates a local 16-bit PCM WAV tone (`offline-synthetic-wav`) to keep the video rendering pipeline moving without crashing.

---

## 12. Backup & Restore Operational Procedure

### Automated Backup:
```powershell
powershell -ExecutionPolicy Bypass -File scripts\backup-db.ps1
```
Creates a timestamped PostgreSQL plain-text dump in `backups\tubepilot_db_YYYYMMDD_HHMMSS.sql`.

### Restore Backup:
```powershell
powershell -ExecutionPolicy Bypass -File scripts\restore-db.ps1 -BackupFile backups\tubepilot_db_YYYYMMDD_HHMMSS.sql
```

### Self-Contained Verification:
To verify backup validity without touching production data:
```powershell
python scripts\verify-backup-restore.py
```
Dumps `tubepilot_db`, creates `tubepilot_restore_test`, restores data, asserts 100% equivalence on all 57 tables and 49 migrations, and drops the test database.

---

## 13. Troubleshooting Common Issues

### Issue 1: Port 5432 Connection Refused
- **Symptom:** `psycopg.OperationalError: connection to server at "127.0.0.1", port 5432 failed`.
- **Cause:** PostgreSQL service stopped.
- **Fix:** Run `Start-Service postgresql-x64-18` as Administrator.

### Issue 2: Celery Worker `Error 10061 connecting to 127.0.0.1:6379`
- **Symptom:** Celery worker logs connection retry loop.
- **Cause:** Local Redis server daemon was not started before Celery.
- **Fix:** Start `python scripts\start-redis-server.py` in Terminal 1. Celery will automatically reconnect.

### Issue 3: Video Assembly Fails with `FFmpeg concat failed`
- **Symptom:** Video assembler raises `RuntimeError`.
- **Cause:** Path escaping issue or temporary disk full on `media/`.
- **Fix:** Ensure at least 2 GB free disk space on drive `E:`. `imageio_ffmpeg` handles quoting automatically.

### Issue 4: AI Engine Reports `FallbackAIProvider` Mode
- **Symptom:** Scripts generate instantly with `is_real_ai: False` warning.
- **Cause:** Ollama is not running on port 11434.
- **Fix:** Launch Ollama via `ollama run qwen2.5:3b`. TubePilot AI automatically reconnects on the next request.

### Issue 5: Upload Rejected with `Status is 'draft'`
- **Symptom:** `HumanApprovalGateway` blocks publishing.
- **Cause:** Working as intended. Unapproved drafts cannot be published.
- **Fix:** Grant human approval via the operator dashboard or `HumanApprovalGateway.grant_approval()`.
