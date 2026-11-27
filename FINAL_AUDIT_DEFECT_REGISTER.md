# TubePilot AI — Final Audit: Defect Register

**Audit Date:** 2026-11-27  
**Auditor Mode:** Independent Defect Classification & Register  

---

## Defect Summary Matrix

| Defect ID | Module | Severity | Title | Status |
| :--- | :--- | :---: | :--- | :---: |
| **DEF-001** | Release / Git | **LOW** | Missing Git release tag `v1.0.0` in repository database | **CONFIRMED** |
| **DEF-002** | AI Engine | **MEDIUM** | Ollama daemon not installed on host machine | **CONFIRMED (HOST PREREQUISITE)** |
| **DEF-003** | Channel Manager | **LOW** | Google OAuth credentials unconfigured in `.env` | **CONFIRMED (USER CONFIGURATION)** |
| **DEF-004** | Frontend | **LOW** | Next.js ESLint configuration uninitialized | **CONFIRMED** |

---

## Detailed Defect Records

### DEF-001: Missing Git release tag `v1.0.0`
- **Module:** Release Management / Git
- **Severity:** LOW (Release Hygiene)
- **Description:** Documentation and commit `e9d9c6c` reference release version 1.0.0, and `VERSION` contains `1.0.0`, but `git tag -l` reveals that `v1.0.0` was not created in the local Git tag database.
- **Reproduction Steps:** Run `git tag -l`. Only `checkpoint-phase2.1-start` is listed.
- **User Impact:** Automated deployment tools relying on `git describe --tags` or tag checkouts will not find `v1.0.0`.
- **Suggested Correction:** Create annotated tag `git tag -a v1.0.0 -m "Release v1.0.0 - Final Version 1.0 Production Release"` pointing to commit `e9d9c6c`.
- **Status:** CONFIRMED (To be fixed during controlled fix stage).

---

### DEF-002: Ollama daemon not installed on host machine
- **Module:** AI Engine / Local Brain
- **Severity:** MEDIUM (Host Dependency)
- **Description:** The AI engine is designed to connect to local Ollama on `127.0.0.1:11434`. The Ollama binary is not installed on the Windows host, and port 11434 is closed. The application automatically and safely falls back to `FallbackAIProvider` (deterministic heuristic simulation).
- **Reproduction Steps:** Probe port 11434 via TCP; run `shutil.which('ollama')`.
- **User Impact:** Content generation operates in simulated fallback mode with static templates rather than live local LLM inference.
- **Suggested Correction:** Operator must run `scripts/install-ollama.ps1` or install Ollama for Windows from `https://ollama.com` and execute `ollama run qwen2.5:3b`.
- **Status:** CONFIRMED (Host environment limitation; application code handles fallback correctly).

---

### DEF-003: Google OAuth credentials unconfigured in `.env`
- **Module:** Channel Manager / Publishing
- **Severity:** LOW (User Configuration)
- **Description:** `GOOGLE_OAUTH_CLIENT_ID` and `GOOGLE_OAUTH_CLIENT_SECRET` are empty in `backend/.env`.
- **Reproduction Steps:** Inspect `backend/.env`.
- **User Impact:** YouTube publishing and live analytics operate in simulated fallback mode (`sim_yt_...`). Live video uploads to YouTube cannot proceed until the operator supplies Google Cloud project credentials.
- **Suggested Correction:** Documented in deployment guide. Operator creates Google Cloud OAuth 2.0 Client ID and pastes keys into `.env`.
- **Status:** CONFIRMED (Expected before first production channel authorization).

---

### DEF-004: Next.js ESLint configuration uninitialized
- **Module:** Frontend / Developer Tooling
- **Severity:** LOW (Developer Hygiene)
- **Description:** Running `npm run lint` in `frontend/` prompts interactively to configure ESLint because `.eslintrc.json` is missing.
- **Reproduction Steps:** Run `npm run lint` in `frontend/`.
- **User Impact:** Developer running `npm run lint` in non-interactive CI environments experiences interactive prompt or failure. (Does not affect production build `npm run build`, which passes 100%).
- **Suggested Correction:** Add `.eslintrc.json` extending `next/core-web-vitals`.
- **Status:** CONFIRMED (Can be fixed during controlled fix stage).
