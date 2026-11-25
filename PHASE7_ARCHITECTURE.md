# TubePilot AI — Phase 7 Architecture Document
## Autonomous Intelligence & Self-Optimization Engine

### 1. Executive Summary
Phase 7 introduces the **Autonomous Intelligence & Self-Optimization Engine** for TubePilot AI. The engine operates as a closed-loop system: analyzing multi-metric channel diagnostics, evaluating video retention drop-off points, discovering evidence-based content opportunities, proposing structured episodic roadmaps, running controlled title/thumbnail A/B experiments, calculating evidence-based release windows, and tracking recommendation outcomes in closed-loop memory.

### 2. Core Architectural Invariants
1. **Permanent Free-First (₹0 Cost Policy)**:
   - Utilizes local models (Ollama Qwen 2.5 3B / Llama 3.2 3B) and local heuristic engines.
   - Zero paid LLM APIs, cloud databases, or subscription dependencies.
2. **Mandatory Human-in-the-Loop Approval**:
   - Zero autonomous public publishing or public comment replies. All draft creations, experiments, and recommendations require explicit operator consent.
   - `can_auto_publish` is hardcoded to `False` across all LangGraph workflows.
3. **Truthful Metric Provenance**:
   - Clear disclosure of data origin (`LIVE_YOUTUBE_API` vs `SYNTHETIC_HEURISTIC_SIMULATION`).
   - Honest limitation disclosures, sample size notices, and explicit separation of correlation from causation.
4. **Controlled Closed-Loop Learning**:
   - Recommendation memory records operator decisions (`ACCEPTED`, `REJECTED`, `MODIFIED`) and measures post-implementation lift (`IMPROVED`, `NO_SIGNIFICANT_CHANGE`, `DECLINED`, `INCONCLUSIVE`).
   - Adaptive scoring feature weights recalibrate only when $\ge 2$ verified outcomes exist, bounded within safe thresholds $[0.10, 0.60]$.
   - No self-modifying source code, security rules, or permissions. Manual operator reset is supported.
5. **Strict Multi-Tenant Isolation**:
   - All models inherit from `BaseTenantModel`.
   - Strict workspace resolution and organization scoping prevent cross-tenant data leakage.

### 3. Data Models (`backend/apps/channel_intelligence/models.py`)
| Model | Description | Key Fields |
|---|---|---|
| `ChannelIntelligenceReport` | Diagnostic channel report | `channel`, `reporting_period_days`, `data_origin`, `confidence_level`, `top_performing_videos`, `retention_diagnostics`, `shorts_vs_longform`, `limitations` |
| `ContentPerformanceAnalysis` | Video-level retention diagnostics | `channel`, `video_draft`, `views`, `avg_view_percentage`, `ctr_percent`, `retention_curve_summary`, `insights` |
| `TopicOpportunity` | Evidence-based content gap | `channel`, `title`, `search_intent`, `content_format`, `opportunity_score`, `audience_demand_evidence`, `converted_draft` |
| `StrategyRecommendation` | Actionable strategic directive | `channel`, `recommendation_type`, `current_situation`, `opportunities`, `recommended_direction`, `status` |
| `OptimizationExperiment` | Controlled A/B experiment | `channel`, `experiment_type`, `hypothesis`, `success_metric`, `status`, `winning_variant`, `conclusion` |
| `ExperimentVariant` | Experiment candidate variant | `experiment`, `variant_label`, `title_text`, `thumbnail_url_or_path`, `measured_ctr`, `measured_impressions` |
| `RecommendationOutcome` | Closed-loop recommendation memory | `recommendation_id`, `user_decision`, `implementation_status`, `baseline_metrics`, `post_implementation_metrics`, `outcome` |
| `LearningAdjustment` | Adaptive scoring feature weights | `channel`, `feature_name`, `default_weight`, `current_weight`, `sample_count`, `is_adaptive_enabled` |

### 4. LangGraph Multi-Agent Orchestration
Implemented in `backend/apps/ai_engine/workflows/intelligence_graph.py`:
```
   [channel_intelligence_agent]
                │
                ▼
   [content_performance_agent]
                │
                ▼
     [topic_opportunity_agent]
                │
                ▼
  [strategy_optimization_agent]
                │
                ▼
     [intelligence_gate_node] ──── (requires_human_approval=True, can_auto_publish=False)
                │
                ▼
              [END]
```
Enforces loop iteration limits (`MAX_ITERATIONS = 10`) and token length safeguards (`MAX_TOKEN_CHAR_LIMIT = 8000`).

### 5. Automation Engine Workflows
The `AutomationOrchestrator` includes 6 recurring workflows:
1. `WEEKLY_CHANNEL_INTELLIGENCE`: Diagnostic reports and optimal publishing windows.
2. `CONTENT_OPPORTUNITY_DISCOVERY`: Discovers and scores high-demand topic opportunities.
3. `PERFORMANCE_IMPROVEMENT`: Identifies retention drop-offs and hook friction.
4. `AUDIENCE_FEEDBACK_INTELLIGENCE`: Synthesizes sentiment, FAQ clusters, and demand signals.
5. `RECOMMENDATION_EVALUATION`: Evaluates post-implementation outcomes and recalibrates adaptive weights.
6. `MONTHLY_STRATEGY_REVIEW`: Generates episodic series proposals and format roadmap reviews.
