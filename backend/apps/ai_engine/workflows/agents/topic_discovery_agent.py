import re
import logging
from typing import Dict, Any
from apps.ai_engine.workflows.state import ResearchWorkflowState
from apps.ai_engine.workflows.schemas import TopicAngles
from apps.ai_engine.workflows.provenance import resolve_agent_provenance, determine_fallback_provenance
from apps.ai_engine.providers.factory import get_ai_provider
from apps.ai_engine.services.quality_gate import DEFECTIVE_PHRASES

logger = logging.getLogger('tubepilot.agents.topic_discovery')

def _has_corrupted_terms(angles_obj: TopicAngles) -> bool:
    combined = " ".join(f"{a.angle_title} {a.hook_concept} {a.why_it_works}" for a in angles_obj.angles)
    return any(re.search(pat, combined, re.IGNORECASE) for pat in DEFECTIVE_PHRASES)

def topic_discovery_agent_node(state: ResearchWorkflowState) -> Dict[str, Any]:
    """
    Agent 2: Topic Discovery & Angle Synthesis Agent
    Uncovers topic-relevant, non-corrupted, high-CTR angles grounded in research report.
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
    is_fallback = provider.__class__.__name__ == 'FallbackAIProvider'
    agent_providers = dict(state.get('agent_providers') or {})
    fallback_reasons = dict(state.get('fallback_reasons') or {})
    knowledge_ctx = state.get('knowledge_context') or {}
    if is_hindi:
        system_instruction = (
            "You are an expert YouTube Concept Strategist for Hindi educational and cultural channels. "
            "Write angle titles, hooks, and rationales in natural, fluent Devanagari Hindi. "
            "Strictly avoid nonsensical machine translations or corporate terms like 'ग्राहक', 'चैरिटी', 'रैर'. Return TopicAngles JSON."
        )
        prompt = (
            f"विषय (Topic): {state['topic_title']}\n"
            f"Language: hi\n"
            f"लक्षित दर्शक (Target Audience): {audience}\n"
            f"मुख्य अंतर्दृष्टि (Key Insights): {'; '.join(insights[:4])}\n\n"
            f"इस विषय पर 2 से 3 सटीक, प्रामाणिक और आकर्षक वीडियो एंगल्स तैयार करें।"
        )
    else:
        system_instruction = "You are a Master YouTube Packaging & Concept Strategist. Return TopicAngles JSON."
        prompt = (
            f"Topic: {state['topic_title']}\n"
            f"Language: {lang}\n"
            f"Audience: {audience}\n"
            f"Insights: {'; '.join(insights[:4])}\n\n"
            f"Formulate 2-3 high-converting, topic-accurate video angles with clear hook concepts."
        )

    try:
        angles: TopicAngles = provider.generate_structured(
            prompt=prompt,
            schema=TopicAngles,
            system_prompt=system_instruction
        )
        if not angles.angles or _has_corrupted_terms(angles):
            raise ValueError("Generated TopicAngles were empty or contained corrupted language tokens.")
        agent_providers['topic_discovery_agent'] = resolve_agent_provenance(is_fallback, knowledge_ctx)
        return {
            'topic_angles': angles.model_dump(),
            'agent_providers': agent_providers,
            'fallback_reasons': fallback_reasons,
            'tokens_consumed': state.get('tokens_consumed', 0) + (60 if is_fallback else 150),
            'step_history': history,
            'status': 'TOPIC_ANGLES_DISCOVERED'
        }
    except Exception as e:
        logger.warning("Primary provider failed or failed validation in topic_discovery_agent (%s). Attempting FallbackAIProvider.", e)
        try:
            from apps.ai_engine.providers.fallback_provider import FallbackAIProvider
            fallback = FallbackAIProvider()
            angles: TopicAngles = fallback.generate_structured(
                prompt=prompt,
                schema=TopicAngles,
                system_prompt=system_instruction
            )
            agent_providers['topic_discovery_agent'] = determine_fallback_provenance(knowledge_ctx)
            fallback_reasons['topic_discovery_agent'] = str(e)
            return {
                'topic_angles': angles.model_dump(),
                'agent_providers': agent_providers,
                'fallback_reasons': fallback_reasons,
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
