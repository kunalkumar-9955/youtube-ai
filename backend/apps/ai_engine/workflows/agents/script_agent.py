import logging
from typing import Dict, Any
from apps.ai_engine.workflows.state import ResearchWorkflowState
from apps.ai_engine.workflows.schemas import ScriptOutput
from apps.ai_engine.providers.factory import get_ai_provider

logger = logging.getLogger('tubepilot.agents.script')

def script_agent_node(state: ResearchWorkflowState) -> Dict[str, Any]:
    """
    Agent 4: Script Generation Agent
    Generates complete production scripts with scene-by-scene visual cues,
    storytelling, narration, and CTA (supporting English & Hindi).
    """
    logger.info("Executing Script Generation Agent for: %s", state['topic_title'])
    history = list(state.get('step_history', []))
    history.append("script_agent")

    idea = state.get('selected_idea')
    if not idea:
        # Fallback to general topic if no idea was generated
        idea = {
            'title': state['topic_title'],
            'format': 'LONG_FORM',
            'audience_profile': 'Target viewers',
            'content_angle': 'Comprehensive walkthrough',
            'hook': f"Why you need to know about {state['topic_title']} today."
        }

    lang = state.get('target_language', 'en')
    is_hindi = lang == 'hi' or any('\u0900' <= c <= '\u097f' for c in state['topic_title'])
    provider = get_ai_provider()

    if is_hindi:
        system_instruction = (
            "You are an accomplished Hindi YouTube Scriptwriter and Retention Director. "
            "Write engaging, culturally authentic spoken Hindi narration in clean Devanagari. "
            "Ensure the script has a captivating 5-second hook, structured storyline, scene-by-scene visual cues, "
            "and a clear closing CTA. For religious or mythological subjects, maintain cultural reverence, distinguishing "
            "established traditions and scriptural stories from interpretations, without fabricating scriptures."
        )
        prompt = (
            f"वीडियो शीर्षक (Title): {idea.get('title')}\n"
            f"प्रारूप (Format): {idea.get('format', 'SHORTS')}\n"
            f"एंगल (Angle): {idea.get('content_angle', '')}\n"
            f"हुक विचार (Hook Concept): {idea.get('hook', '')}\n"
            f"भाषा (Language): शुद्ध एवं प्रवाहमयी देवनागरी हिंदी\n\n"
            f"एक अत्यंत आकर्षक, उच्च-रिटेंशन वाला यूट्यूब वीडियो स्क्रिप्ट तैयार करें। "
            f"प्रारंभिक 5 सेकंड का प्रभावशाली हुक, चरणबद्ध दृश्य-वार (Scene-by-scene) विवरण तथा स्पष्ट कॉल-टू-एक्शन (CTA) सम्मिलित करें।"
        )
    else:
        system_instruction = "You are a professional YouTube Scriptwriter and Retention Director."
        prompt = (
            f"Idea Title: {idea.get('title')}\n"
            f"Format: {idea.get('format')}\n"
            f"Angle: {idea.get('content_angle')}\n"
            f"Hook Concept: {idea.get('hook')}\n"
            f"Language: {lang}\n\n"
            f"Create a high-retention video script. Include an opening 5-second hook, a captivating storyline, "
            f"scene-by-scene visual cues with narrations, and a compelling call-to-action (CTA)."
        )

    try:
        script_obj: ScriptOutput = provider.generate_structured(
            prompt=prompt,
            schema=ScriptOutput,
            system_prompt=system_instruction
        )
        return {
            'script': script_obj.model_dump(),
            'tokens_consumed': state.get('tokens_consumed', 0) + 350,
            'step_history': history,
            'status': 'SCRIPT_GENERATED'
        }
    except Exception as e:
        logger.warning("Primary provider failed in script_agent (%s). Attempting FallbackAIProvider.", e)
        try:
            from apps.ai_engine.providers.fallback_provider import FallbackAIProvider
            fallback = FallbackAIProvider()
            script_obj: ScriptOutput = fallback.generate_structured(
                prompt=prompt,
                schema=ScriptOutput,
                system_prompt=system_instruction
            )
            return {
                'script': script_obj.model_dump(),
                'tokens_consumed': state.get('tokens_consumed', 0) + 100,
                'step_history': history,
                'status': 'SCRIPT_GENERATED'
            }
        except Exception as fb_err:
            logger.exception("Fallback AI provider also failed: %s", fb_err)
            errors = list(state.get('errors', []))
            errors.append(f"Script Agent failed: {str(e)}; fallback failed: {str(fb_err)}")
            return {
                'errors': errors,
                'step_history': history,
                'status': 'FAILED'
            }

