import logging
from typing import Dict, Any
from apps.ai_engine.workflows.state import ResearchWorkflowState
from apps.ai_engine.workflows.schemas import QualityReviewResult
from apps.ai_engine.providers.factory import get_ai_provider

logger = logging.getLogger('tubepilot.agents.review')

def review_agent_node(state: ResearchWorkflowState) -> Dict[str, Any]:
    """
    Agent 5: Quality Review & Safety Compliance Agent
    Validates script quality, hooks, guidelines, and enforces human sign-off.
    """
    logger.info("Executing Quality Review Agent for: %s", state['topic_title'])
    history = list(state.get('step_history', []))
    history.append("review_agent")

    script = state.get('script') or {}
    script_text = script.get('full_script_text', '')

    provider = get_ai_provider()
    prompt = (
        f"Script Title: {script.get('title')}\n"
        f"Format: {script.get('format')}\n"
        f"Script Text:\n{script_text}\n\n"
        f"Evaluate the script for:\n"
        f"1. Hook effectiveness (first 5 seconds)\n"
        f"2. Retention flow & pacing\n"
        f"3. Alignment with YouTube Community Guidelines\n"
        f"4. Confirmation that human approval is required before publishing."
    )

    try:
        review_obj: QualityReviewResult = provider.generate_structured(
            prompt=prompt,
            schema=QualityReviewResult,
            system_prompt="You are an exacting YouTube Content Director and Platform Safety Auditor."
        )
        review_data = review_obj.model_dump()
        # Always enforce human approval regardless of agent output
        review_data['human_approval_required'] = True

        return {
            'review_result': review_data,
            'tokens_consumed': state.get('tokens_consumed', 0) + 120,
            'step_history': history,
            'status': 'REVIEW_COMPLETED' if review_obj.passed else 'REVISION_NEEDED'
        }
    except Exception as e:
        logger.exception("Review Agent error: %s", e)
        errors = list(state.get('errors', []))
        errors.append(f"Review Agent failed: {str(e)}")
        return {
            'errors': errors,
            'step_history': history,
            'status': 'FAILED'
        }

