# TUBEPILOT AI — FINAL CONTENT QUALITY REPORT

**Repository:** `E:\Youtube AI`  
**Verified Replacement Draft ID:** `54d933e4-3ec2-4f24-9ef1-ebefed868c0e` (`PENDING_APPROVAL`)  
**Verified ScriptVersion ID:** `b4794f67-1e63-4f57-8c03-507997221765`  
**Preserved Previous Replacement Draft:** `753fa8dc-696e-431e-982e-7da0e69b523f` (`PENDING_APPROVAL`, unmodified)  
**Preserved Rejected Draft:** `f4242343-ae59-4ac6-b087-c72128808c37` (`REJECTED`, unmodified)  

---

## 1. 100-Point Deterministic Quality Scoring System (`ScriptQualityGate`)

`apps/ai_engine/services/quality_gate.py` enforces identical deterministic gates across both primary Ollama (`qwen2.5:3b`) and fallback (`FallbackAIProvider`) outputs:

| Dimension | Weight | Deterministic Checks Applied |
| :--- | :---: | :--- |
| Topic Relevance | 15 | Non-stopword topic keyword coverage, off-topic tech jargon leakage guard |
| Factual Support & Claim Safety | 20 | Fabricated chapter/verse blocking, unverified historical-fact-as-proof check, attribution verification |
| Actual Information & Content Depth | 20 | Boilerplate filler detection (`GENERIC_FILLER`), novel word count threshold, requested N-point verification |
| Language Fluency | 15 | Devanagari ratio (`>= 0.72` for Hindi), corrupted token/mistranslation blocking (`चैरिटी`, `ग्राहक`, `रैर`), punctuation |
| Structure & Storytelling | 10 | Opening hook, closing CTA, spoken duration vs format threshold (Shorts vs Long-form) |
| Repetition & Originality | 10 | Title copy-paste detection, duplicate sentence check, pairwise Jaccard similarity across points |
| Voice & Visual Readiness | 10 | Minimum 2 structured scenes, clean spoken narration free of `[Camera]` cues, duration alignment |
| **Total** | **100** | **Thresholds: Shorts >= 75, Long-form >= 80, plus zero critical blockers** |

Failed scripts receive `QUALITY_FAILED` or `NEEDS_REVISION` and are strictly blocked from `PENDING_APPROVAL`, video rendering (`assemble_draft_video`), human approval (`HumanApprovalGateway.grant_approval`), and YouTube upload (`verify_upload_safety`).

---

## 2. Before vs. After Comparison

### Before (`753fa8dc-696e-431e-982e-7da0e69b523f` — Generic Filler + Title Gibberish)
> **Title:** *"भगवान शिव से जुड़ी 5 रहस्यमयी पौराणिक मान्यताएँ और उनके अर्थ की एक रैर 60 सेकंड से कम योजना"*  
> **Body:** Generic 4-sentence boilerplate claiming stories are not just stories, zero distinct points on Shiva, no `ScriptVersion` record stored, corrupted token `"रैर"`.

### After (`54d933e4-3ec2-4f24-9ef1-ebefed868c0e` / `ScriptVersion b4794f67-1e63-4f57-8c03-507997221765`)
- **Title:** `भगवान शिव से जुड़ी 5 रहस्यमयी पौराणिक मान्यताएँ और उनके अर्थ`
- **Format:** `LONG_FORM` (promoted cleanly from `SHORTS` because 5 complete explanations take 222 spoken words / ~96s without compressing away factual meaning)
- **Status:** `PENDING_APPROVAL` (linked to `parent_draft: 753fa8dc-696e-431e-982e-7da0e69b523f`)
- **Quality Score:** **100 / 100** (`topic_relevance: 15`, `factual_support: 20`, `content_depth: 20`, `language_fluency: 15`, `structure_storytelling: 10`, `repetition_originality: 10`, `voice_visual_readiness: 10`)
- **Defect Flags:** `[]` (`0` issues)

### Full Replacement Hindi Script (`b4794f67-1e63-4f57-8c03-507997221765`)
> क्या आप भगवान शिव से जुड़ी 5 रहस्यमयी पौराणिक मान्यताएँ और उनके अर्थ को विस्तार से जानते हैं?
>
> आइए पौराणिक परंपरा और प्रतीकात्मक मान्यताओं के संदर्भ में इन्हें समझते हैं।
>
> 1. तीसरा नेत्र (त्रिनेत्र) — मान्यता के अनुसार शिव का तीसरा नेत्र उच्च ज्ञान, विवेक और अंतर्दृष्टि का प्रतीक माना जाता है। परंपरागत कथाओं में इसे अज्ञान और कामना के भस्म होने के रूप में दर्शाया गया है।
>
> 2. नीलकंठ स्वरूप — पौराणिक कथा के अनुसार समुद्र मंथन से निकले हलाहल विष को सृष्टि की रक्षा के लिए शिव ने अपने कंठ में धारण किया, जिससे उनका कंठ नीला पड़ गया और वे नीलकंठ कहलाए।
>
> 3. जटाओं में गंगा का स्थान — धार्मिक मान्यता है कि स्वर्ग से उतरती गंगा के प्रचंड वेग को धरती पर संभालने के लिए शिव ने उन्हें अपनी जटाओं में धारण किया, जो संयम और करुणा का प्रतीक है।
>
> 4. त्रिशूल का प्रतीकात्मक अर्थ — दार्शनिक व्याख्याओं में त्रिशूल के तीन शूल सत्व, रज और तम गुणों तथा सृष्टि, स्थिति और संहार के संतुलन का प्रतीक माने जाते हैं।
>
> 5. डमरू का आध्यात्मिक महत्व — सांस्कृतिक और भक्ति परंपरा में डमरू की ध्वनि को नाद, लय और सृष्टि में समय व ध्वनि के स्पंदन के प्रतीक के रूप में देखा जाता है।
>
> अगर यह जानकारी उपयोगी लगी, तो वीडियो को लाइक करें और चैनल को सब्सक्राइब करें।

---

## 3. Automated Test Execution Evidence (Mocked vs. Live Ollama)

| Suite Command | Scope & Mode | Result | Duration |
| :--- | :--- | :---: | :---: |
| `pytest apps/ai_engine/tests/ -v` | Mocked timeouts/disconnects, 100-pt gate, DB blockers, + live community/publishing graph | **37 passed, 0 failed** | 119.94s |
| `pytest apps/research/tests/ -v` | **LIVE Ollama (`qwen2.5:3b` CPU)** full 5-agent workflow + API + tenant isolation | **6 passed, 0 failed** | 1346.13s |
| `pytest apps/media_engine/tests/ -v` | Offline WAV TTS + Pillow/GDI+ Devanagari cards + FFmpeg MP4 assembly + SHA-256 lock | **6 passed, 0 failed** | 9.95s |
| `pytest apps/seo_engine/tests/ apps/publishing/tests/ -v` | SEO title/desc/Unicode tags + HumanApprovalGateway + tampering/kill-switch guards | **15 passed, 0 failed** (combined 21 w/ media) | 56.78s |
| `npm run build` (`frontend/scripts/safe-build.js`) | TypeScript, ESLint, Next.js 15 production build | **26/26 routes compiled** | — |
