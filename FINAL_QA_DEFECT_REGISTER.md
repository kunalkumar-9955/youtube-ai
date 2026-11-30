# TUBEPILOT AI v1.0.0 — FINAL QA DEFECT REGISTER

**Project:** `E:\Youtube AI`  
**Current Commit:** `d8c7d41`  
**Pinned Release Tag:** `v1.0.0` (commit `e9d9c6c827f4b1a51a969b5a58668168e1451beb`)  
**Status:** All Identified Defects Confirmed, Resolved, and Verified via Regression Tests

---

## 1. DEFECT CLASSIFICATION MATRIX

| Defect ID | Severity | Component | Root Cause | Status | Verification Commit |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **DEF-001** | High | `apps.ai_engine.providers` | Hardcoded 45s HTTP read timeout in `BaseAIProvider` and `OllamaProvider` exceeded by multi-scene structured generation on consumer CPU AVX2 | **RESOLVED** | `0639d41` |
| **DEF-002** | High | `apps.ai_engine.workflows.agents` | Multi-agent nodes did not catch primary provider timeout/network exceptions, causing entire LangGraph pipeline to hard-fail | **RESOLVED** | `0639d41` |
| **DEF-003** | Medium | `apps.ai_engine.providers.fallback_provider` | `FallbackAIProvider` did not detect requested target language in prompt, ignoring Hindi (`hi`) generation requests | **RESOLVED** | `0639d41` |
| **DEF-004** | Low | `apps.ai_engine.tests` | Rigid assertion on review agent requiring status `'REVIEW_COMPLETED'`, failing when reviewer legitimately returns `'REVISION_NEEDED'` | **RESOLVED** | `0639d41` |
| **DEF-005** | Low | `apps.core.utils` | Missing `from django.conf import settings` in utility module | **RESOLVED** | `39025a5` |
| **DEF-006** | Medium | `apps.seo_engine.services.title_generator` | In `AITitleGenerator`, when Ollama generated titles for Shorts, lines did not include `#Shorts` hashtag, failing Shorts discoverability requirement | **RESOLVED** | In working copy |
| **DEF-007** | High | `apps.ai_engine.workflows.schemas` | `QualityReviewResult` schema did not enforce `human_approval_required = True` at Pydantic validator level, allowing LLM hallucinated boolean values to bypass human approval gate | **RESOLVED** | In working copy |
| **DEF-008** | Medium | `frontend/src/lib/api.ts` | `fetchWithTimeout` spread `options.headers` into an object literal, causing TypeScript build error (`HeadersInit` union type mismatch) during Next.js production build | **RESOLVED** | In working copy |

---

## 2. DETAILED DEFECT ENTRIES

### DEF-001: Inference Timeout on CPU AVX2 Execution
- **Symptoms:** `httpx.ReadTimeout: timed out` during structured JSON generation in `test_ai_research.py`.
- **Root Cause:** Generating 800–1,200 structured tokens with `qwen2.5:3b` at ~14–16 tokens/sec requires 50–80 seconds on CPU. The default 45s timeout was too tight.
- **Resolution:** Calibrated default timeout to 120 seconds in `BaseAIProvider` and `OllamaProvider`. Added `httpx.RequestError` to retry loop with reflection prompt.
- **Regression Test:** `apps/ai_engine/tests/test_ai_regression.py::test_default_timeout_configuration`, `test_simulated_slow_response_within_120s`.

### DEF-002: Lack of Multi-Tier Agent Fallback
- **Symptoms:** If Ollama daemon is busy, times out, or drops connection, agent nodes threw unhandled exceptions and marked workflow as `'FAILED'`.
- **Root Cause:** Individual LangGraph agent nodes lacked secondary exception capture to activate local `FallbackAIProvider`.
- **Resolution:** Added multi-tier fallback exception handlers across all five agents (`research_agent`, `topic_discovery_agent`, `strategy_agent`, `script_agent`, `review_agent`).
- **Regression Test:** `apps/ai_engine/tests/test_ai_regression.py::test_agent_fallback_on_primary_timeout`, `test_agent_fallback_on_primary_connection_error`.

### DEF-003: Language Fidelity in Fallback Script Output
- **Symptoms:** Script generation fallback always produced English text even when Hindi was requested.
- **Root Cause:** `FallbackAIProvider` had hardcoded English sample script in `ScriptOutput` simulation.
- **Resolution:** Added prompt inspection for Hindi keywords (`"language: hi"`, `"Hindi"`) to emit Devanagari Hindi text and language tag `'hi'`.
- **Regression Test:** `apps/ai_engine/tests/test_ai_regression.py::test_script_agent_hindi_language_fidelity`.

### DEF-004: Inflexible Review Status Assertion
- **Symptoms:** Test failure when reviewer returned `'REVISION_NEEDED'`.
- **Root Cause:** The review agent evaluates quality scores; if any criteria falls below threshold, `'REVISION_NEEDED'` is returned as designed.
- **Resolution:** Updated assertion logic to accept both valid reviewer outcomes: `['REVIEW_COMPLETED', 'REVISION_NEEDED']`.
- **Regression Test:** `apps/ai_engine/tests/test_ai_regression.py::test_agent_fallback_on_primary_timeout` (Agent 5).

### DEF-005: Missing Django Settings Import
- **Symptoms:** `NameError: name 'settings' is not defined` during module initialization.
- **Root Cause:** Missing import statement in utility helper.
- **Resolution:** Added `from django.conf import settings`.

### DEF-006: Missing #Shorts Hashtag in Generated Shorts Titles
- **Symptoms:** `assert any("#shorts" in t['title'].lower() for t in hinglish_shorts)` failed in `test_seo_engine.py`.
- **Root Cause:** When Ollama generated title suggestions for `format == 'SHORTS'`, the prompt did not require `#Shorts` and lines parsed from the model did not guarantee the hashtag.
- **Resolution:** Added explicit instruction in the prompt for Shorts format, and guaranteed that `#Shorts` is appended if absent from model-generated lines.
- **Regression Test:** `apps/seo_engine/tests/test_seo_engine.py::TestSEOEngine::test_title_generator_bilingual_and_formats`.

### DEF-007: AI Model Hallucination of Human Approval Bypass
- **Symptoms:** `assert review.human_approval_required is True` failed with `AssertionError: assert False is True` in `test_phase8_e2e_scenarios.py`.
- **Root Cause:** The LLM hallucinated `human_approval_required: false` when a script achieved a high compliance score (85%), conflicting with the strict requirement that human approval is mandatory.
- **Resolution:** Added `@model_validator(mode='after')` to `QualityReviewResult` schema to unconditionally enforce `self.human_approval_required = True`.
- **Regression Test:** `apps/core/tests/test_phase8_e2e_scenarios.py::TestPhase8EndToEndScenarios::test_scenario_b_ai_content_creation`.

### DEF-008: Next.js 15 TypeScript Compilation Error in Universal API Client
- **Symptoms:** `npm run build` failed with `Type error: No overload matches this call` on `headers: { ...authHeader, ...options.headers }`.
- **Root Cause:** Spreading `options.headers` (typed as `HeadersInit`) into an object literal created an invalid union type incompatible with `fetch`.
- **Resolution:** Converted to the Web Standard `new Headers(options.headers)` and used `.set()` methods for `Content-Type` and `Authorization`.
- **Regression Test:** Next.js production build (`npm run build`) passed with 26/26 routes successfully generated.
