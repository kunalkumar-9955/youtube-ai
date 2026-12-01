from typing import Dict, Any, List, Optional


PROVENANCE_LABELS = (
    'LIVE_OLLAMA',
    'FALLBACK_GROUNDED',
    'FALLBACK_SIMULATED',
    'MIXED_PROVIDER',
)


def determine_fallback_provenance(knowledge_ctx: Optional[Dict[str, Any]]) -> str:
    """Distinguishes grounded fallback (Wikipedia / curated reference) from simulated heuristic fallback."""
    ctx = knowledge_ctx or {}
    if ctx.get('is_verified_research') or ctx.get('reference_points'):
        return 'FALLBACK_GROUNDED'
    return 'FALLBACK_SIMULATED'


def resolve_agent_provenance(
    is_fallback: bool,
    knowledge_ctx: Optional[Dict[str, Any]] = None,
) -> str:
    """Returns canonical per-agent provider label."""
    if is_fallback:
        return determine_fallback_provenance(knowledge_ctx)
    return 'LIVE_OLLAMA'


def compute_pipeline_provenance(
    agent_providers: Dict[str, str],
    fallback_reasons: Dict[str, str],
    script_provenance: str,
) -> str:
    """Computes truthful pipeline-level provenance across all executed agents."""
    providers = [v for v in (agent_providers or {}).values() if v]
    if not providers:
        return script_provenance or 'FALLBACK_SIMULATED'

    has_live = any(p == 'LIVE_OLLAMA' for p in providers)
    has_fallback = any(p != 'LIVE_OLLAMA' for p in providers) or bool(fallback_reasons)

    if has_live and not has_fallback:
        return 'LIVE_OLLAMA'
    if has_live and has_fallback:
        return 'MIXED_PROVIDER'
    return script_provenance if script_provenance in PROVENANCE_LABELS else 'FALLBACK_SIMULATED'


def build_generation_metadata(
    *,
    agent_providers: Dict[str, str],
    fallback_reasons: Dict[str, str],
    script_data: Dict[str, Any],
    raw_sources: List[Dict[str, Any]],
    knowledge_ctx: Optional[Dict[str, Any]] = None,
    target_format: Optional[str] = None,
) -> Dict[str, Any]:
    """Builds transparent generation provenance & execution metadata for ScriptVersion."""
    script_prov = script_data.get('provenance') or agent_providers.get('script_agent') or 'FALLBACK_SIMULATED'
    pipeline_prov = compute_pipeline_provenance(agent_providers, fallback_reasons, script_prov)
    script_inner_meta = dict(script_data.get('generation_metadata') or {})

    ctx = knowledge_ctx or {}
    retrieved_urls = [s.get('url') for s in (raw_sources or []) if s.get('url')]
    retrieved_titles = [s.get('title') for s in (raw_sources or []) if s.get('title')]

    grounding_mode = script_inner_meta.get('grounding_mode')
    if not grounding_mode:
        if ctx.get('is_verified_research') and ctx.get('reference_points'):
            grounding_mode = 'LIVE_WIKIPEDIA_AND_CURATED_REF'
        elif ctx.get('is_verified_research'):
            grounding_mode = 'LIVE_WIKIPEDIA'
        elif ctx.get('reference_points'):
            grounding_mode = 'CURATED_OFFLINE_REF'
        elif script_prov == 'LIVE_OLLAMA':
            grounding_mode = 'LLM_SYNTHESIS_WITH_RETRIEVED_CONTEXT' if retrieved_urls else 'LLM_SYNTHESIS'
        else:
            grounding_mode = 'HEURISTIC_UNGROUNDED'

    script_reason = fallback_reasons.get('script_agent')
    any_reason = script_reason or (next(iter(fallback_reasons.values())) if fallback_reasons else None)

    return {
        'pipeline_provenance': pipeline_prov,
        'script_provider': script_prov,
        'provider': script_inner_meta.get('provider') or ('FallbackAIProvider' if script_prov != 'LIVE_OLLAMA' else 'OllamaProvider'),
        'model': script_inner_meta.get('model') or '',
        'fallback_used': script_prov != 'LIVE_OLLAMA' or bool(fallback_reasons),
        'fallback_reason': any_reason,
        'fallback_reasons': dict(fallback_reasons or {}),
        'agent_providers': dict(agent_providers or {}),
        'grounding_mode': grounding_mode,
        'retrieved_source_urls': retrieved_urls,
        'retrieved_source_titles': retrieved_titles,
        'speech_rate_wps': script_inner_meta.get('speech_rate_wps'),
        'word_count': script_data.get('word_count'),
        'estimated_duration_sec': script_data.get('estimated_duration_sec'),
        'target_format_requested': target_format or script_inner_meta.get('target_format_requested'),
    }
