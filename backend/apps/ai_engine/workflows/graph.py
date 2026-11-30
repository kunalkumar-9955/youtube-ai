import logging
from typing import Dict, Any
from langgraph.graph import StateGraph, START, END

from apps.ai_engine.workflows.state import ResearchWorkflowState
from apps.ai_engine.workflows.agents.research_agent import research_agent_node
from apps.ai_engine.workflows.agents.topic_discovery_agent import topic_discovery_agent_node
from apps.ai_engine.workflows.agents.strategy_agent import strategy_agent_node
from apps.ai_engine.workflows.agents.script_agent import script_agent_node
from apps.ai_engine.workflows.agents.review_agent import review_agent_node

logger = logging.getLogger('tubepilot.workflows.graph')

def should_continue(state: ResearchWorkflowState) -> str:
    """Conditional edge checking for errors and loop limit safeguards."""
    if state.get('errors') and len(state['errors']) > 0:
        return END
    # Loop and iteration guard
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

    # Register Nodes
    builder.add_node("research", research_agent_node)
    builder.add_node("discovery", topic_discovery_agent_node)
    builder.add_node("strategy", strategy_agent_node)
    builder.add_node("script", script_agent_node)
    builder.add_node("review", review_agent_node)

    # Define Flow with error tolerance
    builder.add_edge(START, "research")
    builder.add_conditional_edges("research", should_continue, {"next": "discovery", END: END})
    builder.add_conditional_edges("discovery", should_continue, {"next": "strategy", END: END})
    builder.add_conditional_edges("strategy", should_continue, {"next": "script", END: END})
    builder.add_conditional_edges("script", should_continue, {"next": "review", END: END})
    builder.add_edge("review", END)

    return builder.compile()

# Singleton compiled graph
research_pipeline = build_research_graph()

def run_full_pipeline(topic_title: str, organization_id: str, language: str = 'en') -> Dict[str, Any]:
    """
    Executes the complete multi-agent workflow and persists artifacts into PostgreSQL 18.
    Strictly tenant-scoped to organization_id.
    """
    initial_state: ResearchWorkflowState = {
        'topic_title': topic_title,
        'organization_id': str(organization_id),
        'target_language': language,
        'raw_sources': [],
        'research_report': None,
        'topic_angles': None,
        'content_ideas': [],
        'selected_idea': None,
        'script': None,
        'review_result': None,
        'status': 'INITIALIZED',
        'errors': [],
        'tokens_consumed': 0,
        'step_history': [],
        'iteration_count': 0,
        'max_iterations': 10
    }

    # Construct fresh pipeline graph to ensure all nodes and fallback providers are active
    pipeline = build_research_graph()
    final_state = pipeline.invoke(initial_state)

    # Persist outputs to PostgreSQL if database models are available
    try:
        from apps.accounts.models import Organization
        from apps.research.models import ResearchTopic, ResearchSource, ContentIdea
        from apps.channels.models import VideoDraft, YouTubeChannel

        org = Organization.objects.filter(id=organization_id).first()
        if org:
            # 1. Update or create ResearchTopic
            topic, _ = ResearchTopic.objects.get_or_create(
                organization=org,
                title=topic_title,
                defaults={'target_language': language, 'status': final_state['status']}
            )
            topic.status = final_state['status']
            topic.save()

            # 2. Persist Sources
            for s in final_state.get('raw_sources', []):
                ResearchSource.objects.get_or_create(
                    organization=org,
                    topic=topic,
                    url=s.get('url', ''),
                    defaults={
                        'channel_title': s.get('channel_title', 'Unknown'),
                        'title': s.get('title', ''),
                        'view_count': s.get('view_count', 0),
                        'relevance_score': s.get('relevance_score', 0.8),
                        'source_type': s.get('source_type', 'PUBLIC_METADATA')
                    }
                )

            # 3. Persist Ideas
            for idea_data in final_state.get('content_ideas', []):
                ContentIdea.objects.get_or_create(
                    organization=org,
                    topic=topic,
                    title=idea_data.get('title', ''),
                    defaults={
                        'format': idea_data.get('format', 'LONG_FORM'),
                        'audience_profile': idea_data.get('audience_profile', ''),
                        'content_angle': idea_data.get('content_angle', ''),
                        'hook': idea_data.get('hook', ''),
                        'estimated_duration_sec': idea_data.get('estimated_duration_sec', 600),
                        'rationale': idea_data.get('rationale', '')
                    }
                )

            # 4. If Script Generated, create or link VideoDraft with human approval enforced
            script_data = final_state.get('script')
            if script_data:
                # Find or assign default channel
                channel = YouTubeChannel.objects.filter(organization=org).first()
                if not channel:
                    channel = YouTubeChannel.objects.create(
                        organization=org,
                        channel_id='UC_DEFAULT_WORKSPACE',
                        title=f"{org.name} Channel",
                        human_approval_required=True
                    )
                review = final_state.get('review_result') or {}
                is_passed = review.get('passed', True) and final_state.get('status') != 'REVISION_NEEDED'

                draft_status = 'PENDING_APPROVAL' if is_passed else 'REJECTED'
                rejection_reason = review.get('notes', '') if not is_passed else ''

                VideoDraft.objects.create(
                    organization=org,
                    channel=channel,
                    title=script_data.get('title', topic_title),
                    script=script_data.get('full_script_text', ''),
                    description=f"Generated script for {topic_title}. Format: {script_data.get('format')}",
                    tags=['ai', 'tubepilot', language],
                    status=draft_status, # Enforces quality gate!
                    rejection_reason=rejection_reason
                )
    except Exception as e:
        logger.exception("Error persisting workflow results: %s", e)

    return final_state
