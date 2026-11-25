# TUBEPILOT AI — PHASE 6 TEST RESULTS REPORT

**Date:** November 25, 2026  
**Project:** TubePilot AI (`E:\Youtube AI`)  
**Environment:** Windows 11 | Python 3.14.5 | Node.js 24 | PostgreSQL 18.0.6 | Redis 7  
**Test Suite Command:** `powershell -ExecutionPolicy Bypass -File .\scripts\test-all.ps1`

---

## 1. Master Verification Summary

```
======================================================
   TUBEPILOT AI - MASTER VERIFICATION SUITE (v2.1)    
======================================================

[1/7] Deep Git Secrets & Credential Exposure Scan...
      PASSED: 277 tracked files & 20 commits scanned. 0 credentials exposed.

[2/7] Backend Django Pytest Suite...
      PASSED: 90 passed in 278.60s (0 failures, 0 errors).

[3/7] Celery & Redis Async Execution Audit...
      PASSED: Direct Redis commands 100%, async non-blocking dispatch verified (136.33 ms).

[4/7] YouTube Research Service & Fallback Integrity Check...
      PASSED: YouTube offline fallback correctly flagged (is_real_data=False).

[5/7] Frontend Next.js Production Build & Types...
      PASSED: 22/22 static pages generated with 0 errors.

[6/7] Database Model & Migration Consistency...
      PASSED: All 47 migrations applied and synchronized.

[7/7] PostgreSQL Backup & Isolated Restore Test...
      PASSED: 161.53 KB backup restored into clean DB. 49/49 tables match.

======================================================
 Master Verification Summary: 7 PASSED, 0 FAILED
======================================================
```

---

## 2. Pytest Test Modules Breakdown (90 Tests Passed)

| Test Module | Tests | Status | Coverage Focus |
|:---|:---:|:---:|:---|
| `apps/core/tests/test_reliability_phase6.py` | 7 | **PASS** | Liveness/Readiness, Service registry, Task lifecycle, Safe recovery, Incidents, Tenant isolation, Resource guard |
| `apps/accounts/tests/test_saas_lifecycle.py` | 4 | **PASS** | Registration, JWT blacklist logout, Member invitations, Sole owner protection |
| `apps/accounts/tests/test_accounts.py` | 2 | **PASS** | Organization creation, tenant RBAC |
| `apps/channels/tests/test_channels.py` | 4 | **PASS** | Channel synchronization, YouTubeChannel models |
| `apps/channels/tests/test_security_multitenant.py` | 3 | **PASS** | Tenant isolation, unauthorized channel access denied |
| `apps/channel_manager/tests/test_channel_manager.py` | 2 | **PASS** | OAuth connection models, snapshot history |
| `apps/channel_manager/tests/test_multichannel_isolation.py` | 3 | **PASS** | Multi-channel credentials, client retrieval isolation |
| `apps/research/tests/test_ai_research.py` | 5 | **PASS** | Topic creation, content ideas, script versions |
| `apps/ai_engine/tests/test_agent_guard.py` | 4 | **PASS** | Allowlist checks, daily invocation quotas, emergency stop |
| `apps/ai_engine/tests/test_community_graph.py` | 2 | **PASS** | LangGraph sanitization, classification, reply generation |
| `apps/ai_engine/tests/test_publishing_graph.py` | 2 | **PASS** | Publishing safety validation graph |
| `apps/media_engine/tests/test_media_engine.py` | 5 | **PASS** | Audio TTS, visual generation, FFmpeg assembly, video hash |
| `apps/seo_engine/tests/test_seo_engine.py` | 4 | **PASS** | Title/Description/Tag scoring, SEO packages |
| `apps/analytics_engine/tests/test_analytics_engine.py` | 3 | **PASS** | Analytics caching, snapshot aggregation |
| `apps/publishing/tests/test_publishing.py` | 6 | **PASS** | Approval gateway, hash verification, emergency kill switch |
| `apps/community_manager/tests/test_community_manager.py` | 6 | **PASS** | Spam detection, comment classification, reply approval gateway |
| `apps/audience_intelligence/tests/test_audience_intelligence.py` | 6 | **PASS** | Sentiment analysis, FAQ clustering, demand signal conversion |
| `apps/automation_engine/tests/test_automation_engine.py` | 6 | **PASS** | Workflow orchestrator, execution concurrency locks |
| `apps/notifications/tests/test_notifications.py` | 4 | **PASS** | Notification creation, filtering, preferences |
| `apps/core/tests/test_health.py` | 2 | **PASS** | Legacy health and overview endpoints |
| `apps/core/tests/test_audit.py` | 2 | **PASS** | Cryptographic hash binding, audit logs |

**Total Backend Pytest Tests:** **90 PASSED, 0 FAILED**

---

## 3. Frontend Next.js Production Build

Command: `pnpm run build` in `frontend/`
Next.js Version: 15.1.7

```
Route (app)                              Size     First Load JS
┌ ƒ /                                    1.28 kB         111 kB
├ ○ /_not-found                          980 B           106 kB
├ ○ /agents                              3.3 kB          113 kB
├ ○ /ai                                  4.75 kB         114 kB
├ ○ /analytics                           5.21 kB         114 kB
├ ○ /approvals                           4.75 kB         114 kB
├ ○ /audience                            3.77 kB         113 kB
├ ○ /automations                         3.73 kB         113 kB
├ ○ /calendar                            4.29 kB         113 kB
├ ○ /channels                            4.21 kB         113 kB
├ ○ /community                           4.35 kB         114 kB
├ ○ /history                             3.83 kB         113 kB
├ ○ /notifications                       2.01 kB         115 kB
├ ○ /production                          5.96 kB         115 kB
├ ○ /publishing                          4.39 kB         114 kB
├ ○ /research                            3.66 kB         117 kB
├ ○ /scripts                             4 kB            113 kB
├ ○ /seo                                 6 kB            115 kB
├ ƒ /settings                            1.76 kB         107 kB
├ ○ /system/operations                   6.8 kB          116 kB
└ ○ /topics                              2.52 kB         116 kB
```
Result: **22/22 static pages generated successfully with 0 type errors.**
