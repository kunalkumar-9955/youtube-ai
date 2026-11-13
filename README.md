# 🚀 TubePilot AI (Phase 1)

> **Free-First, Local-First, Autonomous YouTube Management SaaS Platform**  
> Built with zero compulsory paid API dependencies. Empowering creators to orchestrate channels, research trends, synthesize scripts, generate assets, and publish content with mandatory human-in-the-loop sign-off.

---

## 🎯 Architecture Principles

1. **₹0 Strict Free Policy**: Zero paid API dependencies. Built around local AI models (Ollama), open-source tools (FFmpeg, Piper TTS, ComfyUI), and local/open-source databases.
2. **Mandatory Human-in-the-Loop**: Every video draft, generated asset, and scheduled upload requires explicit human approval before publishing.
3. **Local-First & Scalable**: Runs on consumer hardware (tested on Windows 11, RTX 4050 6GB VRAM, 16GB RAM) with multi-channel and multi-tenant design.
4. **Clean Decoupled Architecture**: Next.js 15+ App Router frontend with Tailwind CSS, Django REST Framework backend, PostgreSQL/SQLite dual-engine DB, and Celery background workers.

---

## 📂 Project Structure

```
TubePilot AI/
├── backend/                  # Django REST Framework backend
│   ├── manage.py
│   ├── pytest.ini
│   ├── requirements.txt
│   ├── tubepilot/            # Core settings, WSGI/ASGI, URLs, Celery
│   └── apps/
│       ├── core/             # Health checks, audit logs, base tenant models
│       ├── accounts/         # Organizations, users, multi-tenant RBAC
│       └── channels/         # YouTube channel profiles, settings, credentials
├── frontend/                 # Next.js TypeScript Tailwind dashboard
│   ├── src/
│   │   ├── app/              # Next.js App Router pages
│   │   ├── components/       # UI & Dashboard widgets
│   │   └── lib/              # API client & TypeScript interfaces
│   └── public/
├── scripts/                  # Automation scripts (database, startup, checks)
├── .env.example              # Template for environment variables
├── .gitignore                # Enterprise-grade Git exclusion list
├── ARCHITECTURE.md           # Deep architectural specification
└── README.md                 # Project documentation
```

---

## ⚡ Quick Start (Development)

### 1. Prerequisites
- Python 3.12+ (tested with Python 3.14)
- Node.js 20+ & pnpm (or npm)
- PostgreSQL 16+ (or automatic SQLite dev fallback)

### 2. Backend Setup
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate   # On Windows
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```
- API Health Check: `http://127.0.0.1:8000/api/v1/health/`
- API Root: `http://127.0.0.1:8000/api/v1/`

### 3. Frontend Setup
```bash
cd frontend
pnpm install   # or npm install
pnpm dev       # or npm run dev
```
- Dashboard UI: `http://127.0.0.1:3000`

---

## 🔒 Security & Privacy

- All sensitive credentials and API tokens are loaded exclusively via environment variables (`.env`).
- Environment files are strictly excluded from Git tracking.
- Secure CORS and HTTP security headers are enabled by default.
- Cross-channel data isolation is enforced at the database query layer via tenant/organization keys.

---

## 📋 License

Open Source under the MIT License.

