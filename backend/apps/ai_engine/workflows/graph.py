import logging
from typing import Dict, Any, Optional
from langgraph.graph import StateGraph, START, END

from apps.ai_engine.workflows.state import ResearchWorkflowState
from apps.ai_engine.workflows.agents.research_agent import research_agent_node
from apps.ai_engine.workflows.agents.topic_discovery_agent import topic_discovery_agent_node
from apps.ai_engine.workflows.agents.strategy_agent import strategy_agent_node
from apps.ai_engine.workflows.agents.script_agent import script_agent_node
from apps.ai_engine.workflows.agents.review_agent import review_agent_node
from apps.ai_engine.workflows.provenance import build_generation_metadata
from apps.ai_engine.services.quality_gate import ScriptQualityGate

logger = logging.getLogger('tubepilot.workflows.graph')

def should_continue(state: ResearchWorkflowState) -> str:
    """Conditional edge checking for errors and loop limit safeguards."""
    if state.get('errors') and len(state['errors']) > 0:
        return END
    current_iter = state.get('iteration_count', 0)
    max_iter = state.get('max_iterations', 10)
    if current_iter >= max_iter:
        logger.warning("Agent loop guard triggered: max iterations (%s) reached.", max_iter)
        state.setdefault('errors', []).append(f"Loop guard: Exceeded max allowed iterations ({max_iter}).")
        return END
    return "next"

def build_research_graph():
    """
    Constructs the 5-Agent TubePilot Research & Script Synthesis StateGraph.
    """
    builder = StateGraph(ResearchWorkflowState)

    builder.add_node("research", research_agent_node)
    builder.add_node("discovery", topic_discovery_agent_node)
    builder.add_node("strategy", strategy_agent_node)
    builder.add_node("script", script_agent_node)
    builder.add_node("review", review_agent_node)

    builder.add_edge(START, "research")
    builder.add_conditional_edges("research", should_continue, {"next": "discovery", END: END})
    builder.add_conditional_edges("discovery", should_continue, {"next": "strategy", END: END})
    builder.add_conditional_edges("strategy", should_continue, {"next": "script", END: END})
    builder.add_conditional_edges("script", should_continue, {"next": "review", END: END})
    builder.add_edge("review", END)

    return builder.compile()

research_pipeline = build_research_graph()

def run_full_pipeline(
    topic_title: str,
    organization_id: str,
    language: str = 'en',
    parent_draft_id: Optional[str] = None,
    target_format: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Executes the complete multi-agent workflow and persists artifacts into PostgreSQL 18.
    Strictly tenant-scoped to organization_id. Never overwrites existing VideoDrafts.
    """
    initial_state: ResearchWorkflowState = {
        'topic_title': topic_title,
        'organization_id': str(organization_id),
        'target_language': language,
        'target_format': target_format,
        'parent_draft_id': str(parent_draft_id) if parent_draft_id else None,
        'raw_sources': [],
        'knowledge_context': None,
        'research_report': None,
        'topic_angles': None,
        'content_ideas': [],
        'selected_idea': None,
        'script': None,
        'review_result': None,
        'agent_providers': {},
        'fallback_reasons': {},
        'status': 'INITIALIZED',
        'errors': [],
        'tokens_consumed': 0,
        'step_history': [],
        'iteration_count': 0,
        'max_iterations': 10
    }

    pipeline = build_research_graph()
    final_state = pipeline.invoke(initial_state)

    try:
        from django.utils.dateparse import parse_datetime
        from apps.accounts.models import Organization
        from apps.research.models import ResearchTopic, ResearchSource, ContentIdea, ScriptVersion
        from apps.channels.models import VideoDraft, YouTubeChannel

        org = Organization.objects.filter(id=organization_id).first()
        if org:
            report = final_state.get('research_report') or {}
            resolved_category = (report.get('category') or 'General')[:128]
            topic_status = 'COMPLETED' if not final_state.get('errors') else 'FAILED'

            # 1. Update or create ResearchTopic
            topic, _ = ResearchTopic.objects.get_or_create(
                organization=org,
                title=topic_title,
                defaults={
                    'target_language': language,
                    'category': resolved_category,
                    'status': topic_status,
                }
            )
            topic.status = topic_status
            topic.category = resolved_category
            topic.target_language = language
            topic.save()

            # 2. Persist Sources with retrieval dates & supporting claims
            for s in final_state.get('raw_sources', []):
                r_date = parse_datetime(s['retrieval_date']) if s.get('retrieval_date') else None
                src_obj, created = ResearchSource.objects.get_or_create(
                    organization=org,
                    topic=topic,
                    url=s.get('url', ''),
                    defaults={
                        'channel_title': s.get('channel_title', 'Unknown')[:255],
                        'title': s.get('title', '')[:255],
                        'view_count': s.get('view_count', 0),
                        'relevance_score': s.get('relevance_score', 0.8),
                        'source_type': s.get('source_type', 'PUBLIC_METADATA')[:32],
                        'retrieval_date': r_date,
                        'supporting_claims': s.get('supporting_claims', []),
                        'is_verified_source': bool(s.get('is_verified_source', False)),
                    }
                )
                if not created:
                    src_obj.supporting_claims = s.get('supporting_claims', src_obj.supporting_claims)
                    src_obj.is_verified_source = bool(s.get('is_verified_source', src_obj.is_verified_source))
                    if r_date:
                        src_obj.retrieval_date = r_date
                    src_obj.save()

            # 3. Persist Ideas
            for idea_data in final_state.get('content_ideas', []):
                ContentIdea.objects.get_or_create(
                    organization=org,
                    topic=topic,
                    title=idea_data.get('title', '')[:255],
                    defaults={
                        'format': idea_data.get('format', 'LONG_FORM'),
                        'audience_profile': idea_data.get('audience_profile', ''),
                        'content_angle': idea_data.get('content_angle', ''),
                        'hook': idea_data.get('hook', ''),
                        'estimated_duration_sec': idea_data.get('estimated_duration_sec', 600),
                        'rationale': idea_data.get('rationale', '')
                    }
                )

            # 4. If Script Generated, run final quality check and create immutable VideoDraft + ScriptVersion
            script_data = final_state.get('script')
            if script_data:
                channel = YouTubeChannel.objects.filter(organization=org).first()
                if not channel:
                    channel = YouTubeChannel.objects.create(
                        organization=org,
                        channel_id='UC_DEFAULT_WORKSPACE',
                        title=f"{org.name} Channel",
                        human_approval_required=True
                    )

                review = final_state.get('review_result') or {}
                gate_res = ScriptQualityGate.evaluate(
                    topic_title=topic_title,
                    script_text=script_data.get('full_script_text', ''),
                    language=script_data.get('language', language),
                    title=script_data.get('title', topic_title),
                    format_type=script_data.get('format', 'SHORTS'),
                    content_points=script_data.get('content_points', []),
                    scenes=script_data.get('scenes', []),
                    sources_notes=report.get('claim_notes', []),
                    require_scenes=True
                )

                is_passed = bool(review.get('passed', False)) and gate_res['passed'] and final_state.get('status') != 'REVISION_NEEDED'
                draft_status = 'PENDING_APPROVAL' if is_passed else gate_res.get('recommended_status', 'QUALITY_FAILED')
                rejection_reason = review.get('notes', '') if not is_passed else ''

                parent_draft_obj = None
                if parent_draft_id:
                    parent_draft_obj = VideoDraft.objects.filter(id=parent_draft_id, organization=org).first()

                # Generate clean SEO-aligned description and tags using SEO components
                from apps.seo_engine.services.tags_generator import TagsHashtagsGenerator
                from apps.seo_engine.services.description_generator import DescriptionGenerator
                tags_list, hashtags_list = TagsHashtagsGenerator().generate_tags_and_hashtags(
                    topic=topic_title,
                    script_text=script_data.get('full_script_text', ''),
                    category=resolved_category,
                    language=script_data.get('language', language),
                )
                source_refs = [f"{s.get('title')} ({s.get('url')})" for s in final_state.get('raw_sources', []) if s.get('url')]
                seo_description = DescriptionGenerator().generate_description(
                    topic=topic_title,
                    script_summary=script_data.get('storyline', ''),
                    target_keywords=tags_list[:5],
                    channel_name=channel.title,
                    hashtags=hashtags_list,
                    source_references=source_refs[:4],
                    language=script_data.get('language', language),
                )

                draft = VideoDraft.objects.create(
                    organization=org,
                    channel=channel,
                    parent_draft=parent_draft_obj,
                    title=script_data.get('title', topic_title)[:255],
                    script=script_data.get('full_script_text', ''),
                    description=seo_description,
                    tags=tags_list[:15],
                    status=draft_status,
                    quality_score=float(gate_res['score_100']),
                    quality_breakdown=gate_res['breakdown'],
                    detected_issues=gate_res['reasons'],
                    rejection_reason=rejection_reason,
                )

                # Normalize scene_breakdown to match both Script Studio UI & FFmpeg assembler keys
                normalized_scenes = []
                for idx, sc in enumerate(script_data.get('scenes', []), start=1):
                    narr = sc.get('narration') or sc.get('audio_narration') or ''
                    dur = int(sc.get('estimated_duration_sec') or sc.get('duration_sec') or 8)
                    normalized_scenes.append({
                        'scene_number': sc.get('scene_number', idx),
                        'visual_cue': sc.get('visual_cue', ''),
                        'audio_narration': narr,
                        'narration': narr,
                        'duration_sec': dur,
                        'estimated_duration_sec': dur,
                        'transition': sc.get('transition', 'CUT'),
                        'visual_generation_prompt': sc.get('visual_generation_prompt', sc.get('visual_cue', '')),
                        'sfx_suggestion': sc.get('sfx_suggestion', ''),
                    })

                sources_payload = {
                    'sources': [
                        {
                            'title': s.get('title', ''),
                            'channel_title': s.get('channel_title', ''),
                            'url': s.get('url', ''),
                            'source_type': s.get('source_type', ''),
                            'retrieval_date': s.get('retrieval_date'),
                            'is_verified_source': s.get('is_verified_source', False),
                            'supporting_claims': s.get('supporting_claims', []),
                        }
                        for s in final_state.get('raw_sources', [])
                    ],
                    'claim_notes': report.get('claim_notes', []),
                    'unverified_warnings': report.get('unverified_warnings', []),
                    'is_verified_research': report.get('is_verified_research', False),
                }

                gen_metadata = build_generation_metadata(
                    agent_providers=final_state.get('agent_providers') or {},
                    fallback_reasons=final_state.get('fallback_reasons') or {},
                    script_data=script_data,
                    raw_sources=final_state.get('raw_sources') or [],
                    knowledge_ctx=final_state.get('knowledge_context'),
                    target_format=target_format,
                )

                script_ver = ScriptVersion.objects.create(
                    organization=org,
                    draft=draft,
                    version_number=1,
                    title=script_data.get('title', topic_title)[:255],
                    language=script_data.get('language', language),
                    format=script_data.get('format', 'SHORTS'),
                    hook=script_data.get('hook', ''),
                    storyline=script_data.get('storyline', ''),
                    content_points=script_data.get('content_points', []),
                    sources_notes=sources_payload,
                    scene_breakdown=normalized_scenes,
                    full_script_text=script_data.get('full_script_text', ''),
                    call_to_action=script_data.get('call_to_action', ''),
                    estimated_duration_sec=int(script_data.get('estimated_duration_sec') or gate_res['estimated_duration_sec']),
                    word_count=int(script_data.get('word_count') or gate_res['word_count']),
                    pronunciation_notes=script_data.get('pronunciation_notes', []),
                    music_mood=script_data.get('music_mood', ''),
                    quality_score=float(gate_res['score_100']),
                    quality_breakdown=gate_res['breakdown'],
                    detected_issues=gate_res['reasons'],
                    defect_flags=gate_res['defect_flags'],
                    quality_status=draft_status,
                    voice_readiness=gate_res['voice_readiness'],
                    visual_readiness=gate_res['visual_readiness'],
                    provenance=gen_metadata['pipeline_provenance'],
                    generation_metadata=gen_metadata,
                )
                final_state['persisted_draft_id'] = str(draft.id)
                final_state['persisted_script_version_id'] = str(script_ver.id)
    except Exception as e:
        logger.exception("Error persisting workflow results: %s", e)

    return final_state
