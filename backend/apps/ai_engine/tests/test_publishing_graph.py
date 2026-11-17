import pytest
from apps.ai_engine.workflows.publishing_graph import build_publishing_workflow

def test_publishing_readiness_graph_execution():
    graph = build_publishing_workflow()
    
    # State 1: Unapproved Draft -> can_public_publish MUST be False
    state_unapproved = {
        'topic': 'Docker Multi-Stage Builds',
        'script_summary': 'Optimizing container images for production.',
        'channel_title': 'Cloud DevOps',
        'video_format': 'LONG_FORM',
        'language': 'en',
        'draft_id': '00000000-0000-0000-0000-000000000001',
        'has_video_file': True,
        'video_file_hash': 'abcdef1234567890',
        'human_approval_status': 'DRAFT',
        'is_public_authorized': False,
        'seo_research': None,
        'metadata_package': None,
        'analytics_insights': None,
        'content_strategy': None,
        'publishing_readiness': None,
        'step_history': [],
        'errors': [],
        'status': 'INITIAL'
    }

    out1 = graph.invoke(state_unapproved)
    assert len(out1['step_history']) == 5
    assert 'seo_research_agent' in out1['step_history']
    assert 'metadata_optimization_agent' in out1['step_history']
    assert 'channel_analytics_agent' in out1['step_history']
    assert 'content_strategy_agent' in out1['step_history']
    assert 'publishing_readiness_agent' in out1['step_history']

    readiness1 = out1['publishing_readiness']
    assert readiness1['human_approval_status'] == 'DRAFT'
    # Absolute Safety Check: AI MUST NOT self-authorize public publishing
    assert readiness1['can_public_publish'] is False

    # State 2: Explicitly Approved Draft with Public Authorization
    state_approved = {
        **state_unapproved,
        'human_approval_status': 'APPROVED',
        'is_public_authorized': True
    }
    out2 = graph.invoke(state_approved)
    readiness2 = out2['publishing_readiness']
    assert readiness2['human_approval_status'] == 'APPROVED'
    assert readiness2['can_public_publish'] is True

