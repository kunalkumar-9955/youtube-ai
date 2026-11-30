import logging
from typing import Dict, Any
from apps.ai_engine.workflows.state import ResearchWorkflowState
from apps.ai_engine.workflows.schemas import ResearchReport
from apps.ai_engine.providers.factory import get_ai_provider
from apps.research.services.youtube_service import YouTubeResearchService

logger = logging.getLogger('tubepilot.agents.research')

def research_agent_node(state: ResearchWorkflowState) -> Dict[str, Any]:
    """
    Agent 1: YouTube Research Agent
    Ingests public metadata & competitor feeds, then generates core insights.
    """
    logger.info("Executing Research Agent for topic: %s", state['topic_title'])
    history = list(state.get('step_history', []))
    history.append("research_agent")

    # Ingest YouTube sources
    yt = YouTubeResearchService()
    yt_res = yt.search_topic_videos(query=state['topic_title'], max_results=4)
    raw_sources = yt_res.get('items', []) if isinstance(yt_res, dict) else yt_res

    # Prompt AI provider to structure the research report
    provider = get_ai_provider()
    sources_summary = "\n".join([f"- {s.get('title')} ({s.get('channel_title')}): {s.get('view_count', 0)} views [{s.get('source_type', 'METADATA')}]" for s in raw_sources])
    prompt = (
        f"Analyze these top-performing video titles on YouTube for the topic '{state['topic_title']}':\n"
        f"{sources_summary}\n\n"
        f"Synthesize the underlying viewer demand, target audience, and key retention insights."
    )

    try:
        report: ResearchReport = provider.generate_structured(
            prompt=prompt,
            schema=ResearchReport,
            system_prompt="You are an expert YouTube Algorithm & Audience Research Analyst."
        )
        return {
            'raw_sources': raw_sources,
            'research_report': report.model_dump(),
            'tokens_consumed': state.get('tokens_consumed', 0) + 120,
            'step_history': history,
            'status': 'RESEARCH_COMPLETED'
        }
    except Exception as e:
        logger.warning("Primary provider failed in research_agent (%s). Attempting FallbackAIProvider.", e)
        try:
            from apps.ai_engine.providers.fallback_provider import FallbackAIProvider
            fallback = FallbackAIProvider()
            report: ResearchReport = fallback.generate_structured(
                prompt=prompt,
                schema=ResearchReport,
                system_prompt="You are an expert YouTube Algorithm & Audience Research Analyst."
            )
            return {
                'raw_sources': raw_sources,
                'research_report': report.model_dump(),
                'tokens_consumed': state.get('tokens_consumed', 0) + 50,
                'step_history': history,
                'status': 'RESEARCH_COMPLETED'
            }
        except Exception as fb_err:
            logger.exception("Fallback AI provider also failed: %s", fb_err)
            errors = list(state.get('errors', []))
            errors.append(f"Research Agent failed: {str(e)}; fallback failed: {str(fb_err)}")
            return {
                'errors': errors,
                'step_history': history,
                'status': 'FAILED'
            }
