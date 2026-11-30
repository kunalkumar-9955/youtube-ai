import logging
from typing import Dict, Any
from apps.ai_engine.workflows.state import ResearchWorkflowState
from apps.ai_engine.workflows.schemas import ContentIdeaList
from apps.ai_engine.providers.factory import get_ai_provider

logger = logging.getLogger('tubepilot.agents.strategy')

def strategy_agent_node(state: ResearchWorkflowState) -> Dict[str, Any]:
    """
    Agent 3: Strategy Agent
    Converts topic angles into actionable, structured video blueprints (both Shorts and Long-Form).
    """
    logger.info("Executing Strategy Agent for: %s", state['topic_title'])
    history = list(state.get('step_history', []))
    history.append("strategy_agent")

    angles = (state.get('topic_angles') or {}).get('angles', [])
    angles_text = "\n".join([f"- {a.get('angle_title')}: {a.get('hook_concept')}" for a in angles])

    lang = state.get('target_language', 'en')
    is_hindi = lang == 'hi' or any('\u0900' <= c <= '\u097f' for c in state['topic_title'])

    provider = get_ai_provider()
    if is_hindi:
        system_instruction = (
            "You are an expert YouTube Content Strategist for Hindi educational and cultural channels. "
            "All generated content idea titles, hooks, angles, and rationales MUST be written in natural, fluent Devanagari Hindi. "
            "Never use disjointed machine translations or irrelevant corporate/commercial terms."
        )
        prompt = (
            f"विषय (Topic): {state['topic_title']}\n"
            f"भाषा (Language): हिंदी (Devanagari)\n"
            f"आधारभूत एंगल्स (Angles):\n{angles_text}\n\n"
            f"इस विषय पर कम से कम 2 विशिष्ट और सम्मोहक वीडियो योजनाएँ (Content Ideas) तैयार करें: "
            f"1. एक 60 सेकंड से कम का YouTube Shorts (त्वरित, रहस्यमयी हुक के साथ)\n"
            f"2. एक विस्तृत लॉन्ग-फॉर्म वीडियो।\n"
            f"सभी शीर्षक और विवरण स्वाभाविक और आकर्षक हिंदी में होने चाहिए।"
        )
    else:
        system_instruction = "You are a Chief YouTube Content Strategist focused on viewer retention and viral packaging."
        prompt = (
            f"Topic: {state['topic_title']}\n"
            f"Language: {lang}\n"
            f"Angles to build upon:\n{angles_text}\n\n"
            f"Generate at least 2 distinct content ideas (include at least one YouTube Shorts <60s and one Long-form video)."
        )

    try:
        ideas_obj: ContentIdeaList = provider.generate_structured(
            prompt=prompt,
            schema=ContentIdeaList,
            system_prompt=system_instruction
        )
        ideas_data = [i.model_dump() for i in ideas_obj.ideas]
        selected = ideas_data[0] if ideas_data else None

        return {
            'content_ideas': ideas_data,
            'selected_idea': selected,
            'tokens_consumed': state.get('tokens_consumed', 0) + 180,
            'step_history': history,
            'status': 'STRATEGY_SYNTHESIZED'
        }
    except Exception as e:
        logger.warning("Primary provider failed in strategy_agent (%s). Attempting FallbackAIProvider.", e)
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
            return {
                'content_ideas': ideas_data,
                'selected_idea': selected,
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
