import logging
from typing import Dict, Any
from apps.ai_engine.workflows.state import ResearchWorkflowState
from apps.ai_engine.workflows.schemas import QualityReviewResult
from apps.ai_engine.workflows.provenance import resolve_agent_provenance, determine_fallback_provenance
from apps.ai_engine.providers.factory import get_ai_provider
from apps.ai_engine.services.quality_gate import ScriptQualityGate

logger = logging.getLogger('tubepilot.agents.review')

def review_agent_node(state: ResearchWorkflowState) -> Dict[str, Any]:
    """
    Agent 5: Quality Review & Safety Compliance Agent
    Executes the 100-point deterministic ScriptQualityGate identically on both primary
    and fallback scripts, preventing low-quality/corrupted content from entering approval.
    """
    logger.info("Executing Quality Review Agent for: %s", state['topic_title'])
    history = list(state.get('step_history', []))
    history.append("review_agent")

    script = state.get('script') or {}
    script_text = script.get('full_script_text', '')
    title = script.get('title', state['topic_title'])
    lang = state.get('target_language', 'en')
    fmt = script.get('format', 'SHORTS')

    gate_result = ScriptQualityGate.evaluate(
        topic_title=state['topic_title'],
        script_text=script_text,
        language=lang,
        title=title,
        format_type=fmt,
        content_points=script.get('content_points', []),
        scenes=script.get('scenes', []),
        sources_notes=(state.get('research_report') or {}).get('claim_notes', []),
        require_scenes=True
    )

    provider = get_ai_provider()
    is_fallback = provider.__class__.__name__ == 'FallbackAIProvider'
    agent_providers = dict(state.get('agent_providers') or {})
    fallback_reasons = dict(state.get('fallback_reasons') or {})
    knowledge_ctx = state.get('knowledge_context') or {}
    prompt = (
        f"Script Title: {title}\n"
        f"Format: {fmt}\n"
        f"Deterministic Score: {gate_result['score_100']}/100\n"
        f"Gate Result: {'PASSED' if gate_result['passed'] else 'FAILED'}\n"
        f"Gate Issues: {'; '.join(gate_result['reasons']) if gate_result['reasons'] else 'None'}\n"
        f"Script Text:\n{script_text[:1500]}\n\n"
        f"Provide QualityReviewResult JSON confirming human approval requirement."
    )

    def _merge_deterministic(review_data: Dict[str, Any], prov_label: str) -> Dict[str, Any]:
        review_data['human_approval_required'] = True
        review_data['score_100'] = gate_result['score_100']
        review_data['compliance_score'] = gate_result['score']
        review_data['score_breakdown'] = gate_result['breakdown']
        review_data['defect_flags'] = gate_result['defect_flags']
        review_data['rejection_reasons'] = gate_result['reasons']
        review_data['review_provenance'] = prov_label

        # Deterministic quality gate holds absolute veto power over LLM opinion
        final_passed = bool(review_data.get('passed', True)) and gate_result['passed']
        review_data['passed'] = final_passed

        if not gate_result['passed']:
            review_data['notes'] = (
                f"Quality gate rejected draft ({gate_result['score_100']}/100, status={gate_result['recommended_status']}). "
                f"Issues: {'; '.join(gate_result['reasons'])}. Defect flags: {gate_result['defect_flags']}."
            )
            review_data['revision_suggestions'] = "; ".join(gate_result['reasons'])
        return review_data

    try:
        review_obj: QualityReviewResult = provider.generate_structured(
            prompt=prompt,
            schema=QualityReviewResult,
            system_prompt="You are an exacting YouTube Content Director and Platform Safety Auditor. Return QualityReviewResult JSON."
        )
        review_data = _merge_deterministic(
            review_obj.model_dump(),
            'DETERMINISTIC_AND_FALLBACK' if is_fallback else 'DETERMINISTIC_AND_OLLAMA'
        )
        agent_providers['review_agent'] = resolve_agent_provenance(is_fallback, knowledge_ctx)
        return {
            'review_result': review_data,
            'agent_providers': agent_providers,
            'fallback_reasons': fallback_reasons,
            'tokens_consumed': state.get('tokens_consumed', 0) + (50 if is_fallback else 120),
            'step_history': history,
            'status': 'REVIEW_COMPLETED' if review_data['passed'] else 'REVISION_NEEDED'
        }
    except Exception as e:
        logger.warning("Primary provider failed in review_agent (%s). Attempting FallbackAIProvider.", e)
        try:
            from apps.ai_engine.providers.fallback_provider import FallbackAIProvider
            fallback = FallbackAIProvider()
            review_obj: QualityReviewResult = fallback.generate_structured(
                prompt=prompt,
                schema=QualityReviewResult,
                system_prompt="You are an exacting YouTube Content Director and Platform Safety Auditor. Return QualityReviewResult JSON."
            )
            review_data = _merge_deterministic(review_obj.model_dump(), 'DETERMINISTIC_AND_FALLBACK')
            agent_providers['review_agent'] = determine_fallback_provenance(knowledge_ctx)
            fallback_reasons['review_agent'] = str(e)
            return {
                'review_result': review_data,
                'agent_providers': agent_providers,
                'fallback_reasons': fallback_reasons,
                'tokens_consumed': state.get('tokens_consumed', 0) + 50,
                'step_history': history,
                'status': 'REVIEW_COMPLETED' if review_data['passed'] else 'REVISION_NEEDED'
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
