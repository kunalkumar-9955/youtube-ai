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

    lang = state.get('target_language', 'en')
    is_hindi = lang == 'hi' or any('\u0900' <= c <= '\u097f' for c in state['topic_title'])

    provider = get_ai_provider()
    if is_hindi:
        system_instruction = (
            "You are an expert YouTube Packaging & Concept Strategist specializing in Hindi cultural and educational content. "
            "All output titles, hooks, and rationales MUST be in natural, culturally respectful Devanagari Hindi. "
            "Strictly avoid literal machine translations, English loan words, or business jargon like 'ग्राहक' or 'चैरिटी'."
        )
        prompt = (
            f"विषय (Topic): {state['topic_title']}\n"
            f"लक्षित दर्शक (Target Audience): {audience}\n"
            f"मुख्य अंतर्दृष्टि (Key Insights): {'; '.join(insights)}\n\n"
            f"इस विषय पर 3 अत्यधिक आकर्षक, प्रामाणिक और उच्च-रिटेंशन वाले वीडियो एंगल्स (Video Angles) तैयार करें। "
            f"प्रत्येक एंगल का शीर्षक और हुक पूरी तरह शुद्ध, स्वाभाविक देवनागरी हिंदी में होना चाहिए।"
        )
    else:
        system_instruction = "You are a Master YouTube Packaging & Concept Strategist."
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
            system_prompt=system_instruction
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
                system_prompt=system_instruction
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

