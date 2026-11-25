# TubePilot AI — Phase 7 Operations & Intelligence Guide

## 1. Navigating the Intelligence Dashboard
The Self-Optimization and Channel Intelligence dashboard is located at `/intelligence` in the frontend application.

### Key Tabs:
1. **Channel Overview & Health**:
   - Visualizes channel health score (0-100), total views, aggregate watch time, and average retention rate.
   - Highlights top-performing topics and underperforming areas.
   - Includes full format breakdown (Long-Form vs Shorts).
2. **Retention & Drop-Offs**:
   - Visual retention curve explorer across 10 normalized timeline checkpoints.
   - Identifies the exact second of primary viewer drop-off and explains the cognitive/pacing reason.
3. **Content Opportunities**:
   - Lists scored opportunities (0-100) based on audience demand, search volume, and competitor gap indicators.
   - Features **1-click "Convert to Video Draft"** to instantly transition an opportunity into the content pipeline.
4. **Strategic Roadmaps**:
   - Actionable multi-part series blueprints and category expansion directives.
   - Operator can approve or reject recommendations directly.
5. **Title & Thumbnail Lab**:
   - Linguistic title analysis, character count, mobile truncation warning (< 60 chars), and 3 alternative angles.
   - Controlled A/B variant experimentation with automated statistical evaluation and winner conclusion.
6. **Publishing Windows**:
   - Optimal release windows by day and UTC/local hour with expected viewer activity ratings.
   - Explicit correlation disclaimer: release windows optimize initial velocity, while retention drives long-term search reach.
7. **Closed-Loop Memory**:
   - Full history of previous recommendations, creator decisions, and observed metric lift.
   - Adaptive scoring weight inspector with manual "Reset to Defaults" button.
8. **Portfolio Benchmarks**:
   - Organization-wide cross-channel comparative table normalized by subscriber tier.

---

## 2. API Endpoints Reference
All endpoints require JWT Bearer Authentication and `X-Organization-ID` header:

| Method | Endpoint | Description |
|---|---|---|
| `GET` / `POST` | `/api/v1/intelligence/report/` | Get latest or generate fresh channel intelligence report |
| `GET` | `/api/v1/intelligence/content-performance/` | List evaluated video retention analyses |
| `GET` / `POST` | `/api/v1/intelligence/topics/` | List or discover evidence-based content opportunities |
| `POST` | `/api/v1/intelligence/topics/<uuid:pk>/convert/` | Convert opportunity into VideoDraft |
| `GET` / `POST` | `/api/v1/intelligence/strategy/` | List or generate strategic recommendations |
| `POST` | `/api/v1/intelligence/title-analysis/` | Analyze title length, mobile truncation, and alternatives |
| `POST` | `/api/v1/intelligence/thumbnail-analysis/` | Inspect local thumbnail image properties |
| `GET` / `POST` | `/api/v1/intelligence/experiments/` | List or create controlled A/B experiments |
| `POST` | `/api/v1/intelligence/experiments/<uuid:pk>/conclude/` | Conclude experiment and measure winning variant |
| `GET` | `/api/v1/intelligence/publishing-times/` | Calculate evidence-based publishing windows |
| `GET` | `/api/v1/intelligence/outcomes/` | List recommendation outcome tracking history |
| `POST` | `/api/v1/intelligence/outcomes/<id>/decision/` | Record creator decision (ACCEPTED / REJECTED) |
| `POST` | `/api/v1/intelligence/outcomes/<id>/evaluate/` | Evaluate post-implementation performance lift |
| `GET` / `POST` | `/api/v1/intelligence/learning-weights/` | Inspect or reset adaptive recommendation weights |
| `GET` | `/api/v1/intelligence/multichannel/` | Portfolio cross-channel benchmarking |

---

## 3. Safe Closed-Loop Learning Controls
The learning engine adjusts feature weights:
$$\text{Weight}_{\text{new}} = \text{clamp}(\text{Weight}_{\text{old}} \pm 0.05, 0.10, 0.60)$$
- Weights are adjusted only when $\ge 2$ verified post-implementation evaluations are recorded.
- System source code, security settings, user permissions, and tenant isolations are strictly immutable.
- Operators can reset weights to default at any time via `POST /api/v1/intelligence/learning-weights/`.
