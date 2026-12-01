import logging
from typing import Dict, Any
from apps.ai_engine.workflows.state import ResearchWorkflowState
from apps.ai_engine.workflows.schemas import ResearchReport
from apps.ai_engine.workflows.provenance import resolve_agent_provenance, determine_fallback_provenance
from apps.ai_engine.providers.factory import get_ai_provider
from apps.research.services.youtube_service import YouTubeResearchService
from apps.research.services.knowledge_service import TopicKnowledgeService

logger = logging.getLogger('tubepilot.agents.research')

def research_agent_node(state: ResearchWorkflowState) -> Dict[str, Any]:
    """
    Agent 1: YouTube & Public Knowledge Research Agent
    Retrieves topic-specific sources, classifies claims, and tags verification status.
    """
    topic_title = state['topic_title']
    lang = state.get('target_language', 'en')
    logger.info("Executing Research Agent for topic: %s", topic_title)
    history = list(state.get('step_history', []))
    history.append("research_agent")

    yt = YouTubeResearchService()
    yt_res = yt.search_topic_videos(query=topic_title, max_results=4)
    raw_sources = yt_res.get('items', []) if isinstance(yt_res, dict) else yt_res

    ks = TopicKnowledgeService()
    knowledge_ctx = yt_res.get('knowledge') if isinstance(yt_res, dict) and yt_res.get('knowledge') else ks.gather_topic_research(topic_title, language=lang)

    # Merge any extra Wikipedia/reference sources if YouTube API returned items separately
    existing_urls = {s.get('url') for s in raw_sources}
    for ks_src in knowledge_ctx.get('sources', []):
        if ks_src.get('url') not in existing_urls:
            raw_sources.append(ks_src)

    provider = get_ai_provider()
    is_fallback_provider = provider.__class__.__name__ == 'FallbackAIProvider'
    agent_providers = dict(state.get('agent_providers') or {})
    fallback_reasons = dict(state.get('fallback_reasons') or {})
    sources_summary = "\n".join([
        f"- {s.get('title')} ({s.get('channel_title')}) [{s.get('source_type', 'METADATA')}]: {' '.join(s.get('supporting_claims', [])[:2])}"
        for s in raw_sources
    ])
    claims_summary = "\n".join([
        f"- [{c.get('classification')}] {c.get('claim')} (Source: {c.get('source_note')})"
        for c in knowledge_ctx.get('claim_notes', [])[:6]
    ])

    prompt = (
        f"Analyze the topic '{topic_title}' (Language: {lang}).\n"
        f"Sources retrieved:\n{sources_summary}\n\n"
        f"Classified claims & reference notes:\n{claims_summary or 'No external claims retrieved.'}\n\n"
        f"Synthesize target_audience, category, and grounded core_insights. "
        f"Do NOT invent URLs, books, or scripture verse numbers."
    )

    try:
        report: ResearchReport = provider.generate_structured(
            prompt=prompt,
            schema=ResearchReport,
            system_prompt="You are an expert YouTube Audience & Fact-Checking Research Analyst. Return ResearchReport JSON."
        )
        report_dict = report.model_dump()
        # Preserve deterministic provenance & grounded knowledge notes
        if not report_dict.get('claim_notes') and knowledge_ctx.get('claim_notes'):
            report_dict['claim_notes'] = knowledge_ctx['claim_notes'][:8]
        if not report_dict.get('unverified_warnings') and knowledge_ctx.get('unverified_warnings'):
            report_dict['unverified_warnings'] = knowledge_ctx['unverified_warnings']
        report_dict['is_verified_research'] = knowledge_ctx.get('is_verified_research', False)
        prov_label = resolve_agent_provenance(is_fallback_provider, knowledge_ctx)
        report_dict['provenance'] = prov_label
        agent_providers['research_agent'] = prov_label

        return {
            'raw_sources': raw_sources,
            'knowledge_context': knowledge_ctx,
            'research_report': report_dict,
            'agent_providers': agent_providers,
            'fallback_reasons': fallback_reasons,
            'tokens_consumed': state.get('tokens_consumed', 0) + (50 if is_fallback_provider else 120),
            'step_history': history,
            'status': 'RESEARCH_COMPLETED'
        }
    except Exception as e:
        logger.warning("Primary provider failed in research_agent (%s). Attempting FallbackAIProvider.", e)
        try:
            from apps.ai_engine.providers.fallback_provider import FallbackAIProvider
            fallback = FallbackAIProvider()
            report: ResearchReport = fallback.generate_structured(
                prompt=prompt,
                schema=ResearchReport,
                system_prompt="You are an expert YouTube Audience & Fact-Checking Research Analyst. Return ResearchReport JSON."
            )
            report_dict = report.model_dump()
            report_dict['is_verified_research'] = knowledge_ctx.get('is_verified_research', False)
            prov_label = determine_fallback_provenance(knowledge_ctx)
            report_dict['provenance'] = prov_label
            agent_providers['research_agent'] = prov_label
            fallback_reasons['research_agent'] = str(e)
            return {
                'raw_sources': raw_sources,
                'knowledge_context': knowledge_ctx,
                'research_report': report_dict,
                'agent_providers': agent_providers,
                'fallback_reasons': fallback_reasons,
                'tokens_consumed': state.get('tokens_consumed', 0) + 50,
                'step_history': history,
                'status': 'RESEARCH_COMPLETED'
            }
        except Exception as fb_err:
            logger.exception("Fallback AI provider also failed: %s", fb_err)
            errors = list(state.get('errors', []))
            errors.append(f"Research Agent failed: {str(e)}; fallback failed: {str(fb_err)}")
            return {
                'errors': errors,
                'step_history': history,
                'status': 'FAILED'
            }
