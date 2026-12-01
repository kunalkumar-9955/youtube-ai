import re
import logging
from typing import Dict, Any
from apps.ai_engine.workflows.state import ResearchWorkflowState
from apps.ai_engine.workflows.schemas import ContentIdeaList
from apps.ai_engine.workflows.provenance import resolve_agent_provenance, determine_fallback_provenance
from apps.ai_engine.providers.factory import get_ai_provider
from apps.ai_engine.services.quality_gate import DEFECTIVE_PHRASES

logger = logging.getLogger('tubepilot.agents.strategy')

def _has_corrupted_ideas(ideas_obj: ContentIdeaList) -> bool:
    combined = " ".join(f"{i.title} {i.hook} {i.content_angle}" for i in ideas_obj.ideas)
    return any(re.search(pat, combined, re.IGNORECASE) for pat in DEFECTIVE_PHRASES)

def strategy_agent_node(state: ResearchWorkflowState) -> Dict[str, Any]:
    """
    Agent 3: Strategy Agent
    Converts topic angles into actionable video blueprints (Shorts & Long-form) with clean titles.
    """
    logger.info("Executing Strategy Agent for: %s", state['topic_title'])
    history = list(state.get('step_history', []))
    history.append("strategy_agent")

    angles = (state.get('topic_angles') or {}).get('angles', [])
    angles_text = "\n".join([f"- {a.get('angle_title')}: {a.get('hook_concept')}" for a in angles])
    lang = state.get('target_language', 'en')
    is_hindi = lang == 'hi' or any('\u0900' <= c <= '\u097f' for c in state['topic_title'])

    provider = get_ai_provider()
    is_fallback = provider.__class__.__name__ == 'FallbackAIProvider'
    agent_providers = dict(state.get('agent_providers') or {})
    fallback_reasons = dict(state.get('fallback_reasons') or {})
    knowledge_ctx = state.get('knowledge_context') or {}
    if is_hindi:
        system_instruction = (
            "You are an expert YouTube Content Strategist for Hindi channels. "
            "Write idea titles, hooks, angles, and rationales in natural, grammatically sound Devanagari Hindi. "
            "Never output gibberish words like 'रैर', 'चैरिटी', or 'ग्राहक'. Return ContentIdeaList JSON."
        )
        prompt = (
            f"विषय (Topic): {state['topic_title']}\n"
            f"Language: hi\n"
            f"आधारभूत एंगल्स (Angles):\n{angles_text}\n\n"
            f"इस विषय पर 2 स्पष्ट वीडियो योजनाएँ बनाएं: एक YouTube Shorts (SHORTS, <60s) और एक विस्तृत वीडियो (LONG_FORM)। "
            f"प्रत्येक शीर्षक शुद्ध हिंदी में हो और मूल विषय के अनुरूप हो।"
        )
    else:
        system_instruction = "You are a Chief YouTube Content Strategist focused on retention and clean packaging. Return ContentIdeaList JSON."
        prompt = (
            f"Topic: {state['topic_title']}\n"
            f"Language: {lang}\n"
            f"Angles to build upon:\n{angles_text}\n\n"
            f"Generate 2 distinct content ideas: one YouTube Shorts (SHORTS <60s) and one Long-form video (LONG_FORM)."
        )

    try:
        ideas_obj: ContentIdeaList = provider.generate_structured(
            prompt=prompt,
            schema=ContentIdeaList,
            system_prompt=system_instruction
        )
        if not ideas_obj.ideas or _has_corrupted_ideas(ideas_obj):
            raise ValueError("Generated ContentIdeaList was empty or contained corrupted Hindi/English terms.")
        ideas_data = [i.model_dump() for i in ideas_obj.ideas]
        selected = ideas_data[0] if ideas_data else None
        agent_providers['strategy_agent'] = resolve_agent_provenance(is_fallback, knowledge_ctx)

        return {
            'content_ideas': ideas_data,
            'selected_idea': selected,
            'agent_providers': agent_providers,
            'fallback_reasons': fallback_reasons,
            'tokens_consumed': state.get('tokens_consumed', 0) + (70 if is_fallback else 180),
            'step_history': history,
            'status': 'STRATEGY_SYNTHESIZED'
        }
    except Exception as e:
        logger.warning("Primary provider failed or failed validation in strategy_agent (%s). Attempting FallbackAIProvider.", e)
        try:
            from apps.ai_engine.providers.fallback_provider import FallbackAIProvider
            fallback = FallbackAIProvider()
            ideas_obj: ContentIdeaList = fallback.generate_structured(
                prompt=prompt,
                schema=ContentIdeaList,
                system_prompt=system_instruction
            )
            ideas_data = [i.model_dump() for i in ideas_obj.ideas]
            selected = ideas_data[0] if ideas_data else None
            agent_providers['strategy_agent'] = determine_fallback_provenance(knowledge_ctx)
            fallback_reasons['strategy_agent'] = str(e)
            return {
                'content_ideas': ideas_data,
                'selected_idea': selected,
                'agent_providers': agent_providers,
                'fallback_reasons': fallback_reasons,
                'tokens_consumed': state.get('tokens_consumed', 0) + 70,
                'step_history': history,
                'status': 'STRATEGY_SYNTHESIZED'
            }
        except Exception as fb_err:
            logger.exception("Fallback AI provider also failed: %s", fb_err)
            errors = list(state.get('errors', []))
            errors.append(f"Strategy Agent failed: {str(e)}; fallback failed: {str(fb_err)}")
            return {
                'errors': errors,
                'step_history': history,
                'status': 'FAILED'
            }
