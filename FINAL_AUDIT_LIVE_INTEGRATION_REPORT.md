# TubePilot AI — Final Audit: Live Integration & Execution Report

**Audit Date:** 2026-11-27  
**Auditor Mode:** Live Execution & Empirical Verification  
**Evaluation Standard:** Explicit distinction between Real, Simulated, Fallback, and Blocked execution.  

---

## 1. Execution Mode Classification Standard

Every test and live execution is classified strictly into one of the following categories:
- **REAL LOCAL EXECUTION:** Real binaries, local databases, or local algorithms executing on host hardware without mocks.
- **REAL NETWORK EXECUTION:** Real external network service reached (e.g. EdgeTTS WebSocket).
- **MOCKED EXECUTION:** Test doubles, unittest mocks, or in-memory stubs replacing real components.
- **SIMULATED EXECUTION:** In-app deterministic simulation engine providing synthetic data with clear provenance disclosure.
- **OFFLINE FALLBACK:** Fallback subsystem activated when primary local daemon (e.g. Ollama) is offline.
- **BLOCKED:** Required external credentials, binaries, or services missing.

---

## 2. Component-by-Component Empirical Verification

### 2.1 Authentication & Session Management
- **Method:** Executed via `APIClient` against live PostgreSQL database.
- **Tests Performed:**
  - User Registration (`auth_register`): Created user `creator_alpha`, organization `Alpha Creative Media`, and owner membership.
  - JWT Issuance: Access and refresh tokens received and parsed.
  - Profile Retrieval (`auth_profile`): Verified user identity under Bearer token.
  - Logout & Blacklist (`auth_logout`): Blacklisted refresh token; subsequent refresh attempts failed with HTTP 401.
- **Execution Classification:** **REAL LOCAL EXECUTION**

### 2.2 Local AI Inference (Ollama)
- **Method:** Probed port 11434 and inspected Ollama process.
- **Observed Result:** Port 11434 closed; `ollama.exe` not installed on host.
- **Provider Status:** `get_ai_provider()` detected offline Ollama daemon and activated `FallbackAIProvider`.
- **Heuristic Quality:** Fallback outputs satisfy Pydantic models (`ResearchReport`, `TopicAngles`, `ScriptOutput`, `QualityReviewResult`) with `is_real_ai: False` disclosure.
- **Execution Classification:** **BLOCKED (Live Ollama) / OFFLINE FALLBACK (Local Pipeline Functional)**

### 2.3 Voice & Audio Synthesis
- **Method:** Executed `scripts/audit_voice_check.py`.
- **Observed Result:**
  - English Narration (`en-US-ChristopherNeural`): Synthesized 4.37s MP3 audio (26,208 bytes) via EdgeTTS network service.
  - Hindi Narration (`hi-IN-MadhurNeural`): Synthesized 4.08s MP3 audio (24,480 bytes) via EdgeTTS network service.
  - Offline Synthesizer (`OfflineFallbackAudioEngine`): Synthesized 2.0s PCM WAV audio (88,244 bytes) purely locally without network.
- **Execution Classification:** **REAL NETWORK EXECUTION (EdgeTTS) / REAL LOCAL EXECUTION (Offline Fallback)**

### 2.4 Video Synthesis & Assembly (FFmpeg)
- **Method:** Probed 4 synthesized sample cuts via `scripts/audit_media_probe.py` using `imageio_ffmpeg` binary (FFmpeg 9.0.2).
- **Observed Output:**
  - `english_longform_sample.mp4`: 1280x720, H.264 High, AAC mono, 19.57s duration, 341.2 KB.
  - `hindi_longform_sample.mp4`: 1280x720, H.264 High, AAC mono, 23.99s duration, 399.7 KB.
  - `english_shorts_sample.mp4`: 1080x1920 (9:16), H.264 High, AAC mono, 15.09s duration, 277.2 KB.
  - `hindi_shorts_sample.mp4`: 1080x1920 (9:16), H.264 High, AAC mono, 17.91s duration, 303.5 KB.
- **Visual Nature:** The videos are composed of high-contrast static storyboard cards with director visual cues, narration lower-thirds, and synchronized audio. They are **not** animated character/3D motion video.
- **Execution Classification:** **REAL LOCAL EXECUTION**

### 2.5 YouTube Data & Analytics API
- **Method:** Inspected `.env` credentials and `YouTubeUploadEngine.execute_upload()`.
- **Observed Result:** `GOOGLE_OAUTH_CLIENT_ID` and `GOOGLE_OAUTH_CLIENT_SECRET` are not configured in `.env`.
- **Engine Behavior:** Upload engine cleanly falls back to safe offline simulation (`sim_yt_...`) and logs explicit notice to `PublishingAuditLog`. Zero public uploads occurred.
- **Execution Classification:** **BLOCKED (Live API) / SIMULATED EXECUTION (Local Pipeline Functional)**

### 2.6 Human Approval Gate & Invariant Gating
- **Method:** Tested unapproved upload attempt, draft tampering, and approved scheduling.
- **Observed Result:**
  - Unapproved draft rejected with `"status is 'draft'"`.
  - Scheduling unapproved draft rejected with `ValueError("Cannot schedule unapproved video")`.
  - Content alteration revokes approval state.
  - `can_auto_publish = False` invariant strictly enforced.
- **Execution Classification:** **REAL LOCAL EXECUTION**

### 2.7 Database Backup & Live Restore
- **Method:** Executed `scripts/verify-backup-restore.py` against live PostgreSQL 18 server.
- **Observed Result:**
  - Backup generated: `tubepilot_db_audit_...sql` (205.16 KB).
  - Restored into verification database `tubepilot_restore_test`.
  - 57 / 57 tables matched 100%.
  - 49 / 49 applied migrations matched 100%.
  - Record counts 100% identical.
- **Execution Classification:** **REAL LOCAL EXECUTION**

---

## 3. Summary of Live Verification

| Subsystem | Live Test Status | Execution Mode | Evidence Location |
| :--- | :---: | :--- | :--- |
| **Authentication & RBAC** | PASSED | REAL LOCAL EXECUTION | PostgreSQL `auth_user`, `accounts_membership` |
| **AI Brain (Ollama)** | BLOCKED | OFFLINE FALLBACK | Port 11434 unreachable; fallback active |
| **Speech Generation** | PASSED | REAL NETWORK & LOCAL | `media/audit_test_audio/*.mp3`, `*.wav` |
| **Video Production** | PASSED | REAL LOCAL EXECUTION | `media/sample_validation/*/*.mp4` (FFmpeg) |
| **YouTube Publishing** | PARTIAL | SIMULATED EXECUTION | `PublishingAuditLog` (OAuth unconfigured) |
| **Approval Gateway** | PASSED | REAL LOCAL EXECUTION | `HumanApprovalGateway`, `test_publishing.py` |
| **Database Backup/Restore** | PASSED | REAL LOCAL EXECUTION | PostgreSQL 18 `verify-backup-restore.py` |
