import logging
from typing import Dict, Any
from apps.ai_engine.workflows.state import ResearchWorkflowState
from apps.ai_engine.workflows.schemas import ScriptOutput
from apps.ai_engine.workflows.provenance import resolve_agent_provenance, determine_fallback_provenance
from apps.ai_engine.providers.factory import get_ai_provider
from apps.ai_engine.services.quality_gate import (
    strip_production_directions,
    estimate_spoken_duration,
    ScriptQualityGate,
)

logger = logging.getLogger('tubepilot.agents.script')

def _enrich_script_metadata(script_dict: Dict[str, Any], language: str, provenance: str) -> Dict[str, Any]:
    """Ensures clean spoken narration, accurate word count, duration alignment, and provenance."""
    clean_full = strip_production_directions(script_dict.get('full_script_text', ''))
    stats = estimate_spoken_duration(clean_full, language)
    script_dict['word_count'] = stats['word_count']

    scenes = script_dict.get('scenes', [])
    total_scene_dur = 0
    is_shorts = script_dict.get('format') == 'SHORTS'
    for sc in scenes:
        sc['narration'] = strip_production_directions(sc.get('narration', ''))
        dur = int(sc.get('estimated_duration_sec') or 0)
        if dur <= 0:
            dur = max(estimate_spoken_duration(sc['narration'], language)['estimated_duration_sec'], 4 if is_shorts else 5)
            sc['estimated_duration_sec'] = dur
        total_scene_dur += dur

    # Use realistic spoken word-count duration so verbose scripts are never mislabeled <60s
    script_dict['estimated_duration_sec'] = stats['estimated_duration_sec'] or total_scene_dur
    script_dict['provenance'] = provenance
    gen_meta = dict(script_dict.get('generation_metadata') or {})
    gen_meta.setdefault('speech_rate_wps', stats.get('speech_rate_wps'))
    gen_meta.setdefault('word_count', stats['word_count'])
    gen_meta['scene_duration_sum_sec'] = total_scene_dur
    script_dict['generation_metadata'] = gen_meta
    return script_dict

def script_agent_node(state: ResearchWorkflowState) -> Dict[str, Any]:
    """
    Agent 4: Script Generation Agent
    Generates informative, structured, voice-ready scripts with distinct content points,
    scene-by-scene visual cues, and claim-type attribution.
    """
    topic_title = state['topic_title']
    logger.info("Executing Script Generation Agent for: %s", topic_title)
    history = list(state.get('step_history', []))
    history.append("script_agent")

    idea = state.get('selected_idea') or {
        'title': topic_title,
        'format': 'SHORTS',
        'audience_profile': 'Target viewers',
        'content_angle': 'Informative breakdown',
        'hook': f"Discover the real insights behind {topic_title}."
    }

    lang = state.get('target_language', 'en')
    is_hindi = lang == 'hi' or any('\u0900' <= c <= '\u097f' for c in topic_title)
    target_lang = 'hi' if is_hindi else 'en'
    requested_fmt = state.get('target_format')
    fmt = requested_fmt if requested_fmt in ('SHORTS', 'LONG_FORM') else idea.get('format', 'SHORTS')

    knowledge_ctx = state.get('knowledge_context') or {}
    ref_points = knowledge_ctx.get('reference_points', [])
    claim_notes = knowledge_ctx.get('claim_notes', [])

    grounded_lines = []
    for idx, pt in enumerate(ref_points, start=1):
        grounded_lines.append(f"[POINT {idx}] {pt['heading']} | {pt['claim_type']} | {pt['explanation']}")
    if not grounded_lines and claim_notes:
        for idx, cn in enumerate(claim_notes[:5], start=1):
            grounded_lines.append(f"[POINT {idx}] {cn.get('source_note', 'Reference')} | {cn.get('classification', 'FACTUAL_VERIFIED')} | {cn.get('claim', '')}")

    grounded_block = "\n".join(grounded_lines)

    provider = get_ai_provider()
    is_fallback_provider = provider.__class__.__name__ == 'FallbackAIProvider'
    agent_providers = dict(state.get('agent_providers') or {})
    fallback_reasons = dict(state.get('fallback_reasons') or {})

    if is_hindi:
        system_instruction = (
            "You are an accomplished Hindi YouTube Scriptwriter. "
            "Write fluent, natural spoken Devanagari Hindi suitable for voiceover narration. "
            "Never put [Camera] or production instructions inside narration text. "
            "For religious/mythological topics, attribute beliefs clearly ('मान्यता है', 'प्रतीक माना जाता है') and NEVER fabricate scripture chapters or verses. "
            "Include distinct content_points and scene-by-scene scenes. Return ScriptOutput JSON."
        )
        shorts_hint = (
            "\nSHORTS PACING RULE: Target 30-60 seconds spoken duration (~80-120 Hindi words total) by keeping each point to 1 crisp sentence without omitting any point."
            if fmt == 'SHORTS' else ""
        )
        prompt = (
            f"मूल विषय: {topic_title}\n"
            f"वीडियो शीर्षक (Title): {idea.get('title')}\n"
            f"प्रारूप (Format): {fmt}\n"
            f"Target Format: {fmt}\n"
            f"Language: hi\n"
            f"आधारभूत तथ्य एवं बिंदु (Grounded Facts):\n{grounded_block or 'Use verified topic knowledge without fabricating facts.'}{shorts_hint}\n\n"
            f"स्पष्ट हुक, सभी मुख्य बिंदुओं की सार्थक व्याख्या, दृश्य-वार वर्णन और प्राकृतिक CTA के साथ पूरा स्क्रिप्ट JSON तैयार करें।"
        )
    else:
        system_instruction = (
            "You are a professional YouTube Scriptwriter. "
            "Write natural spoken narration without mixing camera instructions into spoken dialogue. "
            "Include distinct content_points and scene-by-scene scenes. Never fabricate sources or citations. Return ScriptOutput JSON."
        )
        shorts_hint = (
            "\nSHORTS PACING RULE: Target 30-60 seconds spoken duration (~75-135 words total) using crisp single-sentence points."
            if fmt == 'SHORTS' else ""
        )
        prompt = (
            f"Topic: {topic_title}\n"
            f"Idea Title: {idea.get('title')}\n"
            f"Format: {fmt}\n"
            f"Target Format: {fmt}\n"
            f"Angle: {idea.get('content_angle')}\n"
            f"Hook Concept: {idea.get('hook')}\n"
            f"Language: {lang}\n"
            f"Grounded Facts:\n{grounded_block or 'Provide accurate, concise explanations without generic filler.'}{shorts_hint}\n\n"
            f"Create a structured ScriptOutput JSON with hook, storyline, content_points, scenes, call_to_action, and full_script_text."
        )

    try:
        script_obj: ScriptOutput = provider.generate_structured(
            prompt=prompt,
            schema=ScriptOutput,
            system_prompt=system_instruction
        )
        prov_label = resolve_agent_provenance(is_fallback_provider, knowledge_ctx)
        raw_dump = script_obj.model_dump()
        if is_fallback_provider and raw_dump.get('provenance') in ('FALLBACK_GROUNDED', 'FALLBACK_SIMULATED'):
            prov_label = raw_dump['provenance']
        script_dict = _enrich_script_metadata(
            raw_dump,
            language=target_lang,
            provenance=prov_label
        )
        # Validate primary output quality early: if primary Ollama produced generic filler or corruption, retry with fallback
        if not is_fallback_provider:
            pre_check = ScriptQualityGate.evaluate(
                topic_title=topic_title,
                script_text=script_dict.get('full_script_text', ''),
                language=target_lang,
                title=script_dict.get('title', ''),
                format_type=script_dict.get('format', fmt),
                content_points=script_dict.get('content_points', []),
                scenes=script_dict.get('scenes', []),
                require_scenes=True
            )
            if not pre_check['passed'] and any(f in pre_check['defect_flags'] for f in ['CORRUPTED_PHRASE', 'MISSING_REQUESTED_POINTS', 'GENERIC_FILLER', 'MISSING_SCENES_OR_NARRATION', 'INSUFFICIENT_HINDI_CHARS']):
                raise ValueError(f"Primary LLM script failed strict pre-check: {pre_check['reasons']}")

        agent_providers['script_agent'] = prov_label
        return {
            'script': script_dict,
            'agent_providers': agent_providers,
            'fallback_reasons': fallback_reasons,
            'tokens_consumed': state.get('tokens_consumed', 0) + (100 if is_fallback_provider else 350),
            'step_history': history,
            'status': 'SCRIPT_GENERATED'
        }
    except Exception as e:
        logger.warning("Primary provider failed or failed quality pre-check in script_agent (%s). Attempting FallbackAIProvider.", e)
        try:
            from apps.ai_engine.providers.fallback_provider import FallbackAIProvider
            fallback = FallbackAIProvider()
            script_obj: ScriptOutput = fallback.generate_structured(
                prompt=prompt,
                schema=ScriptOutput,
                system_prompt=system_instruction
            )
            raw_dump = script_obj.model_dump()
            fb_prov = raw_dump.get('provenance') if raw_dump.get('provenance') in ('FALLBACK_GROUNDED', 'FALLBACK_SIMULATED') else determine_fallback_provenance(knowledge_ctx)
            script_dict = _enrich_script_metadata(
                raw_dump,
                language=target_lang,
                provenance=fb_prov
            )
            agent_providers['script_agent'] = fb_prov
            fallback_reasons['script_agent'] = str(e)
            return {
                'script': script_dict,
                'agent_providers': agent_providers,
                'fallback_reasons': fallback_reasons,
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
