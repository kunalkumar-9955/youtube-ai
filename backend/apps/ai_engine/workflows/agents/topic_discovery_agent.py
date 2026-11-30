import logging
from typing import Dict, Any
from apps.ai_engine.workflows.state import ResearchWorkflowState
from apps.ai_engine.workflows.schemas import TopicAngles
from apps.ai_engine.providers.factory import get_ai_provider

logger = logging.getLogger('tubepilot.agents.topic_discovery')

def topic_discovery_agent_node(state: ResearchWorkflowState) -> Dict[str, Any]:
    """
    Agent 2: Topic Discovery & Angle Synthesis Agent
    Uncovers novel, high-CTR angles from the research report.
    """
    logger.info("Executing Topic Discovery Agent for: %s", state['topic_title'])
    history = list(state.get('step_history', []))
    history.append("topic_discovery_agent")

    report = state.get('research_report') or {}
    insights = report.get('core_insights', [])
    audience = report.get('target_audience', 'General audience')

    provider = get_ai_provider()
    prompt = (
        f"Topic: {state['topic_title']}\n"
        f"Audience: {audience}\n"
        f"Insights: {'; '.join(insights)}\n\n"
        f"Formulate 3 high-converting, non-cliché video angles with compelling hook concepts."
    )

    try:
        angles: TopicAngles = provider.generate_structured(
            prompt=prompt,
            schema=TopicAngles,
            system_prompt="You are a Master YouTube Packaging & Concept Strategist."
        )
        return {
            'topic_angles': angles.model_dump(),
            'tokens_consumed': state.get('tokens_consumed', 0) + 150,
            'step_history': history,
            'status': 'TOPIC_ANGLES_DISCOVERED'
        }
    except Exception as e:
        logger.warning("Primary provider failed in topic_discovery_agent (%s). Attempting FallbackAIProvider.", e)
        try:
            from apps.ai_engine.providers.fallback_provider import FallbackAIProvider
            fallback = FallbackAIProvider()
            angles: TopicAngles = fallback.generate_structured(
                prompt=prompt,
                schema=TopicAngles,
                system_prompt="You are a Master YouTube Packaging & Concept Strategist."
            )
            return {
                'topic_angles': angles.model_dump(),
                'tokens_consumed': state.get('tokens_consumed', 0) + 60,
                'step_history': history,
                'status': 'TOPIC_ANGLES_DISCOVERED'
            }
        except Exception as fb_err:
            logger.exception("Fallback AI provider also failed: %s", fb_err)
            errors = list(state.get('errors', []))
            errors.append(f"Topic Discovery Agent failed: {str(e)}; fallback failed: {str(fb_err)}")
            return {
                'errors': errors,
                'step_history': history,
                'status': 'FAILED'
            }

