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
- **Network Dependency:** **YES.** EdgeTTS transmits speech requests to Microsoft cloud endpoints over WebSocket. It cannot synthesize neural voices in an air-gapped offline environment.
- **Offline Behavior:** If offline, the platform automatically switches to `OfflineFallbackAudioEngine`, generating pure local PCM wave audio.

### 3.2 YouTube Data API v3 Quotas
- **Cost:** Free tier provided by Google.
- **Limitation:** Standard free project quota is **10,000 units per day**.
  - A video upload costs 1,600 units.
  - Reading a channel costs 1 unit.
  - Adding a comment reply costs 50 units.
- **Impact:** A single channel can upload at most 6 videos per day on the default free quota before rate limiting.
- **Mitigation:** TubePilot AI implements aggressive caching of channel metadata and analytics snapshots to conserve quota.

### 3.3 Host Hardware Resource Demands
- Running local AI inference (`qwen2.5:3b`) requires an NVIDIA GPU with at least 4 GB VRAM (e.g., RTX 4050) and 16 GB of host system RAM.

---

## 4. Cost Audit Conclusion

TubePilot AI is **100% free of mandatory software subscriptions, paid cloud platforms, and paid LLM token charges**. Every core component can run on a single local machine without billing activation.
