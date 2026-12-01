# TUBEPILOT AI — FINAL SCRIPT PROVENANCE, SHORTS FORMAT & END-TO-END VIDEO VERIFICATION REPORT

**Project:** `E:\Youtube AI`  
**Branch:** `main`  
**Baseline Release Tag:** `v1.0.0` (`v1.0.0^{commit}` = `e9d9c6c827f4b1a51a969b5a58668168e1451beb`, tag object `5518453b1b551b0445f3ad056c37ae629da1b476` — untouched)  
**Audit Date:** 2026-12-01  

---

## 1. Executive Verdict

All requested provenance, format separation, claim-attribution, and full multi-scene video preview verification checks are complete:

- **Script Provenance Resolved:** Audited execution trace of previous Celery task `80a65552-c704-4249-b11b-6ee9197319b9` (`ScriptVersion b4794f67-1e63-4f57-8c03-507997221765` on `VideoDraft 54d933e4-3ec2-4f24-9ef1-ebefed868c0e`) and implemented truthful provenance tracking (`LIVE_OLLAMA`, `FALLBACK_GROUNDED`, `FALLBACK_SIMULATED`, `MIXED_PROVIDER`) with persisted per-agent `generation_metadata` (`research.0003` migration).
- **Separate Validated SHORTS Version Created (`54d933e4` Preserved):** Existing `LONG_FORM` draft `54d933e4-3ec2-4f24-9ef1-ebefed868c0e` (`222` words, `~96s`, `PENDING_APPROVAL`) was left completely untouched. New Celery task `e577aaa1-3756-4ff3-a907-3ca5c59d2cfd` generated a separate `SHORTS` draft `3c413329-1d70-4db7-89ff-497eebd4905e` (`ScriptVersion 70724097-36e9-4db6-9adf-5f6df2542efb`) containing all 5 Shiva mythological beliefs concisely (`118` words, estimated `54s` at `HINDI_SPEECH_RATE_WPS = 2.2`, `100/100` score, `MIXED_PROVIDER` + `script_provider = FALLBACK_GROUNDED`).
- **Complete 7-Scene Audio + Visual + MP4 Preview Verified:** All 7 scenes synthesized via `EdgeTTSEngine` (`hi-IN-MadhurNeural`), rendered as `1080x1920` GDI+-shaped Devanagari scene cards via `generate_scene_card`, assembled into a complete MP4 via `assemble_video_from_scenes` (`55.88s`, `1,102,830` bytes, `h264` `1080x1920` `24.98 fps` + `aac` `24000 Hz mono`), FFmpeg-probed, and visually inspected across start (`1.5s`), mid (`27.94s`), and end (`54.38s`) frames.
- **Publish & Channel Safety Maintained:** Zero drafts approved, zero YouTube uploads triggered, and existing private upload `rYdLrGcm1Ts` (`UploadSession 2e777f7c-311d-4a41-a81f-1104a7853ab4`) and all prior drafts remain untouched.

---

## 2. Script Provenance Audit (`80a65552` & New Provenance Architecture)

### 2.1 Execution Trace of Previous Replacement Task (`80a65552-c704-4249-b11b-6ee9197319b9`)

1. **Agent 1 (`research_agent`):** Queried live Hindi Wikipedia (`शिव`, `शिव पुराण`, `शैव`, `WIKIPEDIA_API`, retrieved `2026-12-01T06:32:03.631465+00:00`). Ollama `qwen2.5:3b` failed attempts 1–2 (`120s` ReadTimeout) and succeeded on attempt 3 (`118,968ms`).
2. **Agent 2 (`topic_discovery_agent`):** Ollama `qwen2.5:3b` succeeded on attempt 1 (`59,033ms`).
3. **Agent 3 (`strategy_agent`):** Ollama `qwen2.5:3b` succeeded on attempt 1 (`105,285ms`).
4. **Agent 4 (`script_agent`):** Ollama `qwen2.5:3b` failed attempts 1–3 (`120s` ReadTimeout each), cascading at `12:16:53` to `FallbackAIProvider` (`1,832ms`), which re-queried `hi.wikipedia.org` and generated the 5 points using `_OFFLINE_TOPIC_REFERENCES['shiva_mythology_hi']`. Previously, `script_agent.py` hardcoded `provenance='FALLBACK_SIMULATED'`, hiding that live Ollama succeeded in Agents 1, 2, 3, and 5 and that Wikipedia/reference grounding was used in Agent 4.
5. **Agent 5 (`review_agent`):** Ollama `qwen2.5:3b` succeeded on attempt 1 (`21,869ms`) alongside deterministic `ScriptQualityGate` (`100/100`).

### 2.2 Implemented Provenance Model & New `SHORTS` Run (`e577aaa1-3756-4ff3-a907-3ca5c59d2cfd`)

Added `backend/apps/ai_engine/workflows/provenance.py`, updated all 5 agents (`research_agent.py`, `topic_discovery_agent.py`, `strategy_agent.py`, `script_agent.py`, `review_agent.py`) + `graph.py`, and migrated `ScriptVersion.generation_metadata` (`research.0003`):

- Canonical labels: `LIVE_OLLAMA`, `FALLBACK_GROUNDED`, `FALLBACK_SIMULATED`, `MIXED_PROVIDER`.
- Observed provenance persisted on new `ScriptVersion 70724097-36e9-4db6-9adf-5f6df2542efb` (`3c413329-1d70-4db7-89ff-497eebd4905e`):
  - `provenance`: **`MIXED_PROVIDER`**
  - `generation_metadata.script_provider`: **`FALLBACK_GROUNDED`**
  - `generation_metadata.grounding_mode`: **`LIVE_WIKIPEDIA_AND_CURATED_REF`**
  - `generation_metadata.agent_providers`:
    - `research_agent`: `FALLBACK_GROUNDED` (Ollama timed out x3)
    - `topic_discovery_agent`: `LIVE_OLLAMA` (`104,031ms`)
    - `strategy_agent`: `LIVE_OLLAMA` (`77,176ms`, attempt 2)
    - `script_agent`: `FALLBACK_GROUNDED` (Ollama timed out x3)
    - `review_agent`: `LIVE_OLLAMA` (`18,880ms`)
  - `generation_metadata.retrieved_source_titles`: `["शिव", "शिव पुराण", "शैव"]`

---

## 3. Format Classification, Configurable Speech Rate & Dual Draft State

- Implemented configurable `_get_speech_rate_wps(language)` in `backend/apps/ai_engine/services/quality_gate.py` reading `HINDI_SPEECH_RATE_WPS` (default `2.2` wps) and `ENGLISH_SPEECH_RATE_WPS` (default `2.5` wps) from Django settings.
- Added concise `SHORTS` synthesis mode in `FallbackAIProvider` and `target_format` propagation through `WorkflowTriggerSerializer`, `TriggerResearchWorkflowView`, `execute_research_workflow_task`, `run_full_pipeline`, and `script_agent_node`.

| Draft ID | ScriptVersion ID | Format | Word Count | Est. Duration | Score | Provenance | Status | Parent Draft |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `3c413329-1d70-4db7-89ff-497eebd4905e` | `70724097-36e9-4db6-9adf-5f6df2542efb` | `SHORTS` | `118` | `54s` (`2.2 wps`) | `100.0` | `MIXED_PROVIDER` | `PENDING_APPROVAL` | `54d933e4-...` |
| `54d933e4-3ec2-4f24-9ef1-ebefed868c0e` | `b4794f67-1e63-4f57-8c03-507997221765` | `LONG_FORM` | `222` | `96s` | `100.0` | `FALLBACK_SIMULATED` | `PENDING_APPROVAL` | `753fa8dc-...` |
| `63d342fa-f983-4865-ba9d-3916166482c1` | `974dfab5-9bbb-4b9b-afa6-a254c64ab0de` | `SHORTS` | `233` | `96s` | `98.0` | `FALLBACK_SIMULATED` | `NEEDS_REVISION` | `753fa8dc-...` |
| `753fa8dc-696e-431e-982e-7da0e69b523f` | — | — | — | — | `0.0` | — | `PENDING_APPROVAL` | `null` |
| `f4242343-ae59-4ac6-b087-c72128808c37` | — | — | — | — | `0.0` | — | `REJECTED` | `null` |
| `f8d747c0-a97b-4950-ab28-e47477b62e93` | — | — | — | — | `0.0` | — | `UPLOADED_PRIVATE` | `null` |

---

## 4. Source & Claim Attribution Audit

Verified exact mapping in `backend/apps/research/services/knowledge_service.py` and `ScriptVersion 70724097-36e9-4db6-9adf-5f6df2542efb`:

- **Retrieved Wikipedia Sources (`sources_notes.sources`):**
  1. `शिव` (`https://hi.wikipedia.org/wiki/%E0%A4%B6%E0%A4%BF%E0%A4%B5`, `WIKIPEDIA_API`, retrieved `2026-12-01T13:48:51.446681+00:00`)
  2. `शिव पुराण` (`https://hi.wikipedia.org/wiki/%E0%A4%B6%E0%A4%BF%E0%A4%B5_%E0%A4%AA%E0%A5%81%E0%A4%B0%E0%A4%BE%E0%A4%A3`, `WIKIPEDIA_API`, retrieved `2026-12-01T13:48:51.446681+00:00`)
  3. `शैव` (`https://hi.wikipedia.org/wiki/%E0%A4%B6%E0%A5%88%E0%A4%B5`, `WIKIPEDIA_API`, retrieved `2026-12-01T13:48:51.446681+00:00`)
- **All 5 Script Content Points (Truthful Attribution Verified):**
  1. `तीसरा नेत्र (त्रिनेत्र)` -> `SYMBOLIC_INTERPRETATION`
  2. `नीलकंठ स्वरूप` -> **`TRADITIONAL_BELIEF`** (updated from `SCRIPTURE_SUPPORTED` so no unverified scripture proof is implied)
  3. `जटाओं में गंगा का स्थान` -> `TRADITIONAL_BELIEF`
  4. `त्रिशूल का प्रतीकात्मक अर्थ` -> `SYMBOLIC_INTERPRETATION`
  5. `डमरू का आध्यात्मिक महत्व` -> `ORAL_TRADITION`

Zero fabricated citations (`FABRICATED_CITATION` absent) and explicit mythological framing (`परंपरा में`, `पौराणिक मान्यता है कि`, `धार्मिक मान्यता में`, `शैव दर्शन में`, `भक्ति परंपरा में`) preserved in every point.

---

## 5. Complete 7-Scene Voice, Visual Card & FFmpeg MP4 Preview Verification

Executed `scratch/verify_full_video_preview.py` directly against `ScriptVersion 70724097-36e9-4db6-9adf-5f6df2542efb` (`3c413329-1d70-4db7-89ff-497eebd4905e`) into scratch directory `C:\Users\Kunal Kumar\.gemini\antigravity\brain\a5f29304-d311-4df0-8fae-dc52d56f201c\scratch\full_video_preview\` without modifying `VideoDraft.status` or uploading to YouTube:

- **Audio Engine:** `EdgeTTSEngine` (`hi-IN-MadhurNeural`), all 7 scenes synthesized:
  - Scene 1: `7.73s` (`46,368` bytes)
  - Scene 2: `9.60s` (`57,600` bytes)
  - Scene 3: `8.33s` (`49,968` bytes)
  - Scene 4: `8.26s` (`49,536` bytes)
  - Scene 5: `9.14s` (`54,864` bytes)
  - Scene 6: `9.05s` (`54,288` bytes)
  - Scene 7: `3.77s` (`22,608` bytes)
- **Visual Card Mode:** `STATIC_STORYBOARD_SLIDESHOW` (`is_motion_video: false`), rendered via `generate_scene_card(..., format_type='SHORTS')` using Windows GDI+ Devanagari shaping (`Nirmala UI`) at `1080x1920`.
- **Assembled Output MP4 (`shiva_shorts_preview.mp4`):**
  - **File size:** `1,102,830` bytes (`7` scenes concatenated)
  - **SHA-256:** `2d18e00efb582b165408b68c076c6acfc7fdcdd309dd7c67a97365e7f8561f0e`
  - **FFmpeg Probe (`Duration` / Streams):**
    - `Duration: 00:00:55.88` (aligns tightly with `54s` script speech-rate estimate)
    - `Stream #0:0`: `h264 (High)`, `yuv420p(progressive)`, `1080x1920`, `24.98 fps` (`25 tbr`)
    - `Stream #0:1`: `aac (LC)`, `24000 Hz`, `mono`, `103 kb/s`
- **Visual Frame Inspection:** Extracted `frame_1_at_1.5s.png` (`SCENE 01 / 07`), `frame_2_at_27.94s.png` (`SCENE 04 / 07`), and `frame_3_at_54.38s.png` (`SCENE 07 / 07`) and visually verified crisp Hindi Devanagari shaping, proper vowel conjuncts/matras, readable lower-third voiceover text, and zero blank or clipped frames.

---

## 6. Script Studio Frontend & API Verification

- Updated `frontend/src/lib/types.ts`, `frontend/src/lib/api.ts`, and `frontend/src/app/scripts/page.tsx` to display `generation_metadata` (`pipeline_provenance`, `script_provider`, `grounding_mode`, `speech_rate_wps`, per-agent `agent_providers` badges, and `fallback_reason`) and accept `target_format`.
- `npm run build` (`scripts/safe-build.js`, `.next` isolated from dev server `.next-dev`) succeeded with **`26/26`** static/dynamic routes compiled cleanly.
- `GET http://127.0.0.1:8000/api/v1/research/scripts/` returned HTTP `200` (`68,668` bytes, `3` `ScriptVersion` entries including `70724097` and `b4794f67` with full `generation_metadata`).
- `GET http://127.0.0.1:3000/scripts` returned HTTP `200` (`50,121` bytes HTML containing `Script Studio`).
- **Limitation Observed on Live Browser Screenshot:** Chrome DevTools browser verification failed to attach because Chrome remote debugging was inactive (`Could not find DevToolsActivePort for chrome at C:\Users\Kunal Kumar\AppData\Local\Google\Chrome\User Data\DevToolsActivePort`). Interactive DOM screenshot verification in Chrome requires enabling `chrome://inspect/#remote-debugging`.

---

## 7. Automated Test Results (Executed After Final Code Edits)

- `pytest apps/ai_engine/tests/test_ai_regression.py -v`: **`32 passed`** (`133.05s`) — covers provenance labels (`MIXED_PROVIDER`, `FALLBACK_GROUNDED`, `LIVE_OLLAMA`), configurable `HINDI_SPEECH_RATE_WPS`, 30–60s `SHORTS` synthesis, `TRADITIONAL_BELIEF` attribution, and quality/safety blocks.
- `pytest apps/media_engine apps/seo_engine apps/publishing apps/research -v`: **`27 passed, 2 warnings`** (`6919.26s`, live CPU Ollama unmocked tests in `test_ai_research.py` accounted for the majority of wall-clock runtime).

---

## 8. Safety & Baseline Verification

- `UploadSession 2e777f7c-311d-4a41-a81f-1104a7853ab4` -> `youtube_video_id = rYdLrGcm1Ts`, `visibility = PRIVATE`, `status = COMPLETED` (untouched).
- Git tag `v1.0.0` -> `v1.0.0^{commit} = e9d9c6c827f4b1a51a969b5a58668168e1451beb` (untouched).
- Five background services operational (`Ollama :11434`, `Redis 7 :6379`, `Celery worker` running updated code, `Django :8000`, `Next.js :3000`).
