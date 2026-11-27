# TubePilot AI — Final Audit: Cost & Dependency Report

**Audit Date:** 2026-11-27  
**Auditor Mode:** Independent Cost, Architecture & External Dependency Audit  
**Target Policy:** Zero Mandatory Subscription Cost vs. Open-Source vs. External Cloud Services  

---

## 1. Analysis of Cost, Open-Source & External Service Policy

The audit prompt explicitly requires distinguishing between:
- **Zero Mandatory Subscription Cost:** TubePilot AI does not require any paid subscription, paid API key, credit card, or proprietary commercial licensing to install, run, and operate in local mode.
- **Open-Source Software (FOSS):** Core components of TubePilot AI (Django, Celery, PostgreSQL, Pillow, FFmpeg via imageio-ffmpeg) are true open-source software under permissive/copyleft licenses (BSD, MIT, PostgreSQL, LGPL/GPL).
- **Network-Dependent External Services (Proprietary / Closed):** Certain external capabilities (Microsoft EdgeTTS, Google YouTube Data API v3) are proprietary external cloud services. While currently accessible at zero mandatory subscription cost without upfront billing, they are **not** open-source software. They require active outbound internet egress, and their future availability, API interfaces, rate limits, or pricing structures cannot be guaranteed by TubePilot AI.

### Audit Finding:
TubePilot AI strictly achieves **Zero Mandatory Subscription Cost**. It provides local, offline, free-first fallbacks for speech and AI, but relies on external proprietary APIs for live YouTube publishing and neural voice synthesis.

---

## 2. Dependency Breakdown, Licensing & Infrastructure Matrix

| Subsystem / Tool | Provider / License Type | Nature of Component | Mandatory Paid Subscription? | Quotas / Limits / Persistence | Network Dependency |
| :--- | :--- | :--- | :---: | :--- | :---: |
| **Local AI Inference** | Ollama / Open Source (MIT) | Self-hosted SLM Runner | **NO (₹0)** | Bound by host CPU/RAM/VRAM | Fully Offline |
| **LLM Model** | Qwen 2.5 3B (Apache 2.0) | Open Weights Model | **NO (₹0)** | Local disk storage (~1.9 GB) | Fully Offline |
| **Video Assembler** | FFmpeg (LGPL / GPL) | Open-Source Executable | **NO (₹0)** | Local CPU/GPU rendering | Fully Offline |
| **Visual Scene Renderer** | Pillow (HPND) | Open-Source Python Lib | **NO (₹0)** | Local image rendering | Fully Offline |
| **Database** | PostgreSQL 18 (PostgreSQL License) | Production RDBMS | **NO (₹0)** | Full ACID disk persistence | Fully Offline |
| **Task Broker (Local)** | `fakeredis.TcpFakeServer` (BSD-3) | In-Memory Redis Emulator | **NO (₹0)** | Volatile RAM only (No RDB/AOF) | Fully Offline |
| **Task Broker (Production)** | Redis 7 (RSAL / SSPL / BSD) | Genuine Production Daemon | **NO (₹0)** | RDB snapshots & AOF logging | Fully Offline |
| **Task Worker** | Celery (BSD) | Open-Source Worker | **NO (₹0)** | Local Python worker daemon | Fully Offline |
| **Web Framework** | Django 6 (BSD) / Next.js 16 (MIT) | Open-Source Frameworks | **NO (₹0)** | Local HTTP servers | Fully Offline |
| **Neural Voice (Primary)** | Microsoft Edge TTS (`edge-tts`) | Proprietary Cloud WebSocket | **NO (₹0)** | Microsoft Azure Speech endpoints | **Requires Internet** |
| **Offline Voice (Fallback)** | Python `wave` synthesis (PSFL) | Local Audio Tone Generator | **NO (₹0)** | Generates local WAV audio | Fully Offline |
| **YouTube Data API v3** | Google Cloud Console | Proprietary Cloud API | **NO (₹0)** | Quota bucket allocations | **Requires Internet** |
| **YouTube Analytics API** | Google Cloud Console | Proprietary Cloud API | **NO (₹0)** | Analytics request quotas | **Requires Internet** |

---

## 3. External Service Limitations & Operational Boundaries

### 3.1 Microsoft EdgeTTS (Network-Dependent External Service)
- **Nature:** Proprietary closed cloud service hosted by Microsoft (`wss://speech.platform.bing.com/consumer/speech/synthesize/readaloud/edge/v1`).
- **Cost:** Currently accessible without an API key, developer account, or billing credit card.
- **Availability Disclaimer:** Because this service is operated entirely by Microsoft and not governed by an open-source license, **its future availability, terms of use, latency, and pricing cannot be guaranteed**.
- **Network Dependency:** **YES (Online Service).** Requires outbound TLS WebSocket connectivity on port 443.
- **Offline Behavior & Distinction:** If internet access is unavailable or connections fail, the platform automatically switches to `OfflineFallbackAudioEngine`. **Crucial distinction:** The offline fallback is a pure local Python PCM WAV tone synthesizer (using `wave` and `math.sin`) designed to prevent pipeline crashes during isolated offline testing; it is **not** equivalent neural speech synthesis.

### 3.2 YouTube Data API v3 Quotas & Separate Bucket Architecture
- **Cost:** Free tier provided by Google Cloud Console.
- **Project Quota Configuration:** Google Cloud Console divides YouTube Data API v3 usage into distinct quota buckets rather than a single monolithic calculation.
- **Current Official Quota Bucket Allocations:**
  - **`videos.insert` (Video Uploads):** **100 calls per day** (dedicated upload bucket).
  - **`search.list` (Search Queries):** **100 calls per day** (dedicated search bucket).
  - **Other Read & Write Endpoints:** **10,000 units per day combined pool** (`channels.list`, `videos.list`, `playlists.list` consume 1 unit each; comment threads consume 50 units each).
- **Critical Operator Advisory:** Previous assumptions that `videos.insert` consumed 1,600 units from a single 10,000-unit pool (allowing only 6 uploads per day) are **outdated**. With separate buckets, projects typically have an independent 100 uploads/day ceiling. However, **operators must inspect their exact project limits directly in the Google Cloud Console** (`console.cloud.google.com/apis/api/youtube.googleapis.com/quotas`), as Google assigns and customizes quotas based on project verification status, audit history, and quota extension approvals.

### 3.3 Redis: In-Memory Emulator vs. Genuine Production Redis 7
- **Current Runtime Status:** TubePilot AI runs `scripts/start-redis-server.py`, which instantiates `fakeredis.TcpFakeServer` listening on `127.0.0.1:6379`.
- **Classification:** This is an **in-memory Redis-compatible emulator**, NOT a genuine Redis 7 production daemon.
- **Absence of Persistence:** `fakeredis.TcpFakeServer` stores all keys and queues strictly in Python process RAM. It does **not** provide RDB disk snapshots, Append-Only File (AOF) journals, memory eviction policies, or process restart recovery. Terminating the Python process clears all queued messages and cached states.
- **Production Redis 7 Availability on Windows:** An audit of the Windows environment confirmed that no genuine Redis 7 server, Memurai binary, or Redis Windows service is installed.
- **Production Redis 7 Safe Setup Options:**
  1. **Option A (WSL2 Ubuntu — Recommended):**
     ```powershell
     wsl --install -d Ubuntu
     wsl -d Ubuntu -u root
     apt update && apt install -y redis-server
     sed -i 's/^appendonly no/appendonly yes/' /etc/redis/redis.conf
     service redis-server start
     ```
  2. **Option B (Memurai Developer Edition for Windows):**
     Download and install the native Windows Redis 7 compatible engine from `https://www.memurai.com/`. Runs as a native Windows service with full disk persistence.
  3. **Option C (Docker Container):**
     ```powershell
     docker run -d --name tubepilot-redis -p 6379:6379 -v redis-data:/data redis:7-alpine redis-server --appendonly yes
     ```
- **Celery Verification Policy:** Celery solo worker (`task-3067`) is verified healthy against the `fakeredis` emulator. Celery must only be tested and switched to genuine Redis when a real Redis 7 server is safely installed and configured.

### 3.4 Host Hardware Resource Demands: CPU vs GPU Inference
- **CPU Inference Support:** Ollama and its underlying `llama.cpp` runtime support **pure CPU inference** via AVX2 / AVX-512 instructions. An NVIDIA GPU is **not** an absolute prerequisite.
- **Hardware Profile Comparison:**
  - **CPU-Only Mode (Minimum):** Requires a modern multi-core x86 CPU (4+ physical cores) and 8–16 GB of system RAM. Generation speed for a 3B model (e.g., `qwen2.5:3b`) ranges between **8 and 15 tokens/second**, which is viable for background batch script generation.
  - **GPU Accelerated Mode (Recommended):** An NVIDIA GPU with 4+ GB VRAM (e.g., RTX 4050/3060) with CUDA acceleration enables generation speeds of **40 to 80+ tokens/second** and frees host CPU/RAM for concurrent video rendering.

---

## 4. Cost & Dependency Audit Conclusion

TubePilot AI is **100% free of mandatory software subscriptions, paid cloud platforms, and paid LLM token charges**. Every core component can run on a single local machine without billing activation. However, external integrations (EdgeTTS, YouTube API) represent external network dependencies whose future terms and availability remain under third-party control.
