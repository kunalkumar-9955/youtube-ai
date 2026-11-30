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

    from apps.ai_engine.services.quality_gate import ScriptQualityGate

    script = state.get('script') or {}
    script_text = script.get('full_script_text', '')
    title = script.get('title', state['topic_title'])
    lang = state.get('target_language', 'en')

    # Step 1: Run deterministic Quality Gate checks
    gate_result = ScriptQualityGate.evaluate(
        topic_title=state['topic_title'],
        script_text=script_text,
        language=lang,
        title=title,
        format_type=script.get('format', 'SHORTS')
    )

    provider = get_ai_provider()
    prompt = (
        f"Script Title: {title}\n"
        f"Format: {script.get('format')}\n"
        f"Script Text:\n{script_text}\n\n"
        f"Deterministic Gate Result: {'PASSED' if gate_result['passed'] else 'FAILED'}\n"
        f"Gate Issues: {'; '.join(gate_result['reasons']) if gate_result['reasons'] else 'None'}\n\n"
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
        review_data['human_approval_required'] = True
        
        # Enforce deterministic quality gate: if deterministic checks fail, force passed=False
        final_passed = review_obj.passed and gate_result['passed']
        review_data['passed'] = final_passed
        if not gate_result['passed']:
            review_data['notes'] = (
                f"Quality gate rejected draft. Issues: {'; '.join(gate_result['reasons'])}. "
                f"Defect flags: {gate_result['defect_flags']}."
            )

        return {
            'review_result': review_data,
            'tokens_consumed': state.get('tokens_consumed', 0) + 120,
            'step_history': history,
            'status': 'REVIEW_COMPLETED' if final_passed else 'REVISION_NEEDED'
        }
    except Exception as e:
        logger.warning("Primary provider failed in review_agent (%s). Attempting FallbackAIProvider.", e)
        try:
            from apps.ai_engine.providers.fallback_provider import FallbackAIProvider
            fallback = FallbackAIProvider()
            review_obj: QualityReviewResult = fallback.generate_structured(
                prompt=prompt,
                schema=QualityReviewResult,
                system_prompt="You are an exacting YouTube Content Director and Platform Safety Auditor."
            )
            review_data = review_obj.model_dump()
            review_data['human_approval_required'] = True

            # Enforce deterministic quality gate in fallback path
            final_passed = review_obj.passed and gate_result['passed']
            review_data['passed'] = final_passed
            if not gate_result['passed']:
                review_data['notes'] = (
                    f"Quality gate rejected draft in fallback evaluation. Issues: {'; '.join(gate_result['reasons'])}. "
                    f"Defect flags: {gate_result['defect_flags']}."
                )

            return {
                'review_result': review_data,
                'tokens_consumed': state.get('tokens_consumed', 0) + 50,
                'step_history': history,
                'status': 'REVIEW_COMPLETED' if final_passed else 'REVISION_NEEDED'
            }
        except Exception as fb_err:
            logger.exception("Fallback AI provider also failed: %s", fb_err)
            errors = list(state.get('errors', []))
            errors.append(f"Review Agent failed: {str(e)}; fallback failed: {str(fb_err)}")
            return {
                'errors': errors,
                'step_history': history,
                'status': 'FAILED'
            }

