# TubePilot AI — Final Audit: Cost & Dependency Report

**Audit Date:** 2026-11-27  
**Auditor Mode:** Independent Cost, Architecture & External Dependency Audit  
**Target Policy:** Permanent Free-First Policy (₹0 Operational Cost)  

---

## 1. Analysis of the "₹0 Permanent Cost" Policy

The audit prompt explicitly requires distinguishing between:
- **Definition A:** No mandatory subscription or paid API is required for the local setup.
- **Definition B:** All external services are permanently free and unlimited.

### Audit Finding:
TubePilot AI strictly satisfies **Definition A**.  
It does **NOT** and cannot satisfy Definition B because third-party platforms (Google YouTube API, Microsoft EdgeTTS) enforce usage quotas and terms of service.

---

## 2. Dependency Breakdown & Cost Matrix

| Subsystem / Tool | Provider / License | Mandatory Paid Subscription? | Quotas / Limits | Network Dependency |
| :--- | :--- | :---: | :--- | :---: |
| **Local AI Inference** | Ollama / Open Source (MIT) | **NO (₹0)** | Bound only by local GPU/RAM | Fully Offline |
| **LLM Model** | Qwen 2.5 3B (Apache 2.0) | **NO (₹0)** | Free download, runs locally | Fully Offline |
| **Video Assembler** | FFmpeg (LGPL / GPL) | **NO (₹0)** | Local CPU/GPU rendering | Fully Offline |
| **Visual Scene Renderer** | Pillow (HPND) | **NO (₹0)** | Local image rendering | Fully Offline |
| **Database** | PostgreSQL 18 (PostgreSQL License) | **NO (₹0)** | Local database server | Fully Offline |
| **Task Broker** | Redis 7 (RSAL / SSPL / BSD) | **NO (₹0)** | Local TCP socket | Fully Offline |
| **Task Worker** | Celery (BSD) | **NO (₹0)** | Local Python worker | Fully Offline |
| **Web Framework** | Django 6 (BSD) / Next.js 15 (MIT) | **NO (₹0)** | Local HTTP servers | Fully Offline |
| **Neural Voice (Primary)** | Microsoft Edge TTS (edge-tts) | **NO (₹0)** | Free public speech endpoint | **Requires Internet** |
| **Offline Voice (Fallback)** | Python `wave` synthesis | **NO (₹0)** | Generates local WAV audio | Fully Offline |
| **YouTube Data API v3** | Google Developer Console | **NO (₹0)** | 10,000 quota units / day | **Requires Internet** |
| **YouTube Analytics API** | Google Developer Console | **NO (₹0)** | Free tier quota | **Requires Internet** |

---

## 3. External Service Limitations & Operational Boundaries

### 3.1 Microsoft EdgeTTS
- **Cost:** Free (no API key, account, or billing credit card required).
- **Network Dependency:** **YES (Online Service).** EdgeTTS transmits speech synthesis requests over WebSockets to Microsoft Azure Cognitive Speech endpoints (`speech.platform.bing.com`). It is **not** truly offline.
- **Offline Behavior & Distinction:** If internet access is unavailable, the platform automatically switches to `OfflineFallbackAudioEngine`. **Important distinction:** The offline fallback is a pure local Python PCM WAV tone synthesizer (using `wave` and `math.sin`) designed to prevent pipeline crashes during isolated offline testing; it is **not** equivalent neural speech synthesis.

### 3.2 YouTube Data API v3 Quotas & Granular Method Costs
- **Cost:** Free tier provided by Google Cloud.
- **Project Quota Configuration:** Standard default project quota is **10,000 units per day**, though developers can request higher project-specific quotas from Google.
- **Method-Specific Quota Breakdown (Official Google API Documentation):**
  - `videos.insert` (Uploading a video): **1,600 units** per invocation.
  - `search.list` (Keyword and competitor research): **100 units** per invocation.
  - `commentThreads.insert` / `comments.insert` (Posting community replies): **50 units** per invocation.
  - `channels.list` / `videos.list` / `playlists.list` (Metadata reads): **1 unit** per call.
  - `youtubeAnalytics.reports.query` (Analytics API): Operates under separate daily requests quotas.
- **Accurate Quota Impact:** It is inaccurate to state that a 10,000-unit quota "automatically equals six uploads per day." If an application performs channel reads (1 unit), research searches (100 units), and comment replies (50 units), the remaining quota for `videos.insert` (1,600 units) will vary accordingly. If zero search/comment calls are made, 10,000 / 1,600 allows up to 6 video uploads in a 24-hour cycle.

### 3.3 Host Hardware Resource Demands: CPU vs GPU Inference
- **CPU Inference Support:** Ollama and its underlying `llama.cpp` runtime support **pure CPU inference** via AVX2 / AVX-512 instructions. An NVIDIA GPU is **not** an absolute prerequisite.
- **Hardware Profile Comparison:**
  - **CPU-Only Mode (Minimum):** Requires a modern multi-core x86 CPU (4+ physical cores) and 8–16 GB of system RAM. Generation speed for a 3B model (e.g., `qwen2.5:3b`) ranges between **8 and 15 tokens/second**, which is viable for background batch script generation.
  - **GPU Accelerated Mode (Recommended):** An NVIDIA GPU with 4+ GB VRAM (e.g., RTX 4050/3060) with CUDA acceleration enables generation speeds of **40 to 80+ tokens/second** and frees host CPU/RAM for concurrent video rendering.

---

## 4. Cost Audit Conclusion

TubePilot AI is **100% free of mandatory software subscriptions, paid cloud platforms, and paid LLM token charges**. Every core component can run on a single local machine without billing activation.
