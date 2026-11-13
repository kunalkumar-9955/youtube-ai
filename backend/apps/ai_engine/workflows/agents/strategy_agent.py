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

    provider = get_ai_provider()
    prompt = (
        f"Topic: {state['topic_title']}\n"
        f"Language: {state.get('target_language', 'en')}\n"
        f"Angles to build upon:\n{angles_text}\n\n"
        f"Generate at least 2 distinct content ideas (include at least one YouTube Shorts <60s and one Long-form video)."
    )

    try:
        ideas_obj: ContentIdeaList = provider.generate_structured(
            prompt=prompt,
            schema=ContentIdeaList,
            system_prompt="You are a Chief YouTube Content Strategist focused on viewer retention and viral packaging."
        )
        ideas_data = [i.model_dump() for i in ideas_obj.ideas]
        # Auto-select the top idea for script drafting
        selected = ideas_data[0] if ideas_data else None

        return {
            'content_ideas': ideas_data,
            'selected_idea': selected,
            'tokens_consumed': state.get('tokens_consumed', 0) + 180,
            'step_history': history,
            'status': 'STRATEGY_SYNTHESIZED'
        }
    except Exception as e:
        logger.exception("Strategy Agent error: %s", e)
        errors = list(state.get('errors', []))
        errors.append(f"Strategy Agent failed: {str(e)}")
        return {
            'errors': errors,
            'step_history': history,
            'status': 'FAILED'
        }
