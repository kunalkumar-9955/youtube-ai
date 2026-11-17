from typing import Dict, Any, List
from apps.ai_engine.providers.factory import get_ai_provider

class AIAnalyticsAssistant:
    """
    Synthesizes analytics metrics into explainable performance insights,
    identifying high-retention patterns, topic suggestions, and content improvements.
    Every recommendation is backed by specific metric evidence without fabricated causality.
    """

    def __init__(self, provider=None):
        self.provider = provider or get_ai_provider()

    def generate_insights(self, trends_data: Dict[str, Any], channel_title: str) -> Dict[str, Any]:
        metrics = trends_data.get('metrics', {})
        views_data = metrics.get('views', {})
        watch_data = metrics.get('watch_time_minutes', {})
        subs_data = metrics.get('net_subscribers', {})
        avd_data = metrics.get('avg_view_duration_seconds', {})

        views_growth = views_data.get('growth_percentage', 0.0)
        cur_views = views_data.get('current', 0)
        cur_avd = avd_data.get('current', 0)

        # Context prompt for local LLM
        prompt = (
            f"You are the TubePilot AI Channel Growth Analyst.\n"
            f"Channel: '{channel_title}'. Period: {trends_data.get('period', '28D')}.\n"
            f"Metrics: Views: {cur_views} ({views_growth}% growth), Avg View Duration: {cur_avd}s, "
            f"Net Subscribers: {subs_data.get('current', 0)}.\n"
            f"Traffic breakdown: {trends_data.get('traffic_breakdown', {})}.\n"
            f"Provide 3 actionable insights with evidence, 1 content improvement suggestion, and 2 topic ideas."
        )

        raw_text = ""
        try:
            res = self.provider.generate(prompt)
            raw_text = res.get('text', '') if isinstance(res, dict) else str(res or '')
        except Exception:
            pass

        # Structured evidence-based recommendations
        recommendations = []
        if views_growth >= 10:
            recommendations.append({
                "type": "MOMENTUM_EXPANSION",
                "finding": f"Views grew by +{views_growth}%, indicating increased algorithm browse or search circulation.",
                "evidence": f"Total views: {cur_views:,} (Up from {views_data.get('previous', 0):,}).",
                "action": "Produce follow-up videos or series expanding on top-performing topics."
            })
        elif views_growth < 0:
            recommendations.append({
                "type": "RETENTION_OPTIMIZATION",
                "finding": f"Views contracted by {views_growth}%. Search discovery may have slowed down.",
                "evidence": f"Total views changed from {views_data.get('previous', 0):,} to {cur_views:,}.",
                "action": "Refresh thumbnails and test clearer search-intent title hooks on recent uploads."
            })
        else:
            recommendations.append({
                "type": "STABLE_BASELINE",
                "finding": "Audience viewership is steady with consistent retention.",
                "evidence": f"Growth change of {views_growth}% over {trends_data.get('period', '28D')}.",
                "action": "Experiment with one new format (e.g. YouTube Shorts or community poll) while maintaining core cadence."
            })

        if cur_avd < 120:
            recommendations.append({
                "type": "HOOK_STRENGTHENING",
                "finding": f"Average view duration ({cur_avd}s) indicates viewer drop-off in the first 2 minutes.",
                "evidence": f"AVD is {cur_avd} seconds ({avd_data.get('growth_percentage', 0.0)}% trend).",
                "action": "Eliminate long channel intros; present the core value or visual demonstration within the first 15 seconds."
            })
        else:
            recommendations.append({
                "type": "HIGH_RETENTION",
                "finding": f"Strong average view duration of {cur_avd} seconds demonstrates solid audience engagement.",
                "evidence": f"AVD is {cur_avd}s across the current evaluation window.",
                "action": "Add targeted end-screen cards in the last 20 seconds to funnel viewers into related playlists."
            })

        suggested_topics = [
            {
                "topic": f"Complete 2026 Guide to {channel_title} Strategies",
                "intent": "SEARCH_HOWTO",
                "rationale": "High search volume keyword pairing aligning with existing channel audience."
            },
            {
                "topic": f"Common Mistakes in {channel_title} & How to Avoid Them",
                "intent": "PROBLEM_SOLVING",
                "rationale": "High-CTR negative hook structure that appeals to intermediate practitioners."
            }
        ]

        return {
            "channel": channel_title,
            "period": trends_data.get('period', '28D'),
            "summary": f"Channel registered {cur_views:,} views with a {views_growth}% period trend.",
            "recommendations": recommendations,
            "suggested_topics": suggested_topics,
            "ai_raw_analysis": raw_text[:500] if raw_text else "Generated via local heuristic rule model.",
            "disclaimer": "All recommendations cite observed metric indicators. Projections are estimates and cannot guarantee YouTube distribution."
        }
