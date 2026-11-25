import os
import pytest
from django.utils import timezone
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from apps.accounts.models import Organization, Membership
from apps.channels.models import YouTubeChannel, VideoDraft
from apps.channel_intelligence.models import (
    ChannelIntelligenceReport,
    ContentPerformanceAnalysis,
    TopicOpportunity,
    StrategyRecommendation,
    OptimizationExperiment,
    ExperimentVariant,
    RecommendationOutcome,
    LearningAdjustment
)
from apps.channel_intelligence.services.channel_analyzer import ChannelIntelligenceEngine
from apps.channel_intelligence.services.content_evaluator import ContentPerformanceIntelligence
from apps.channel_intelligence.services.topic_discovery_engine import IntelligentTopicDiscoveryEngine
from apps.channel_intelligence.services.strategy_optimizer import StrategyOptimizationEngine
from apps.channel_intelligence.services.title_thumbnail_evaluator import TitleThumbnailIntelligenceEngine
from apps.channel_intelligence.services.publishing_time_analyzer import PublishingTimeIntelligence
from apps.channel_intelligence.services.learning_engine import AutonomousLearningEngine
from apps.channel_intelligence.services.multichannel_analyzer import MultiChannelIntelligenceEngine
from apps.ai_engine.workflows.intelligence_graph import create_intelligence_graph

User = get_user_model()


@pytest.fixture
def intelligence_setup(db):
    user = User.objects.create_user(username='intel_lead', email='lead@tubepilot.io', password='TestPassword123!')
    org = Organization.objects.create(name='Intelligence Alpha Org', slug='intel-alpha-org')
    Membership.objects.create(user=user, organization=org, role='OWNER')

    channel = YouTubeChannel.objects.create(
        organization=org,
        channel_id='UC_TEST_INTEL_101',
        title='Autonomous Code Hub',
        subscriber_count=12400,
        view_count=850000,
        video_count=45,
        human_approval_required=True,
        is_active=True
    )

    client = APIClient()
    client.force_authenticate(user=user)
    client.defaults['HTTP_X_ORGANIZATION_ID'] = str(org.id)

    # Secondary tenant for isolation tests
    user_b = User.objects.create_user(username='tenant_b_user', email='b@tubepilot.io', password='TestPassword123!')
    org_b = Organization.objects.create(name='Tenant Beta Org', slug='tenant-beta-org')
    Membership.objects.create(user=user_b, organization=org_b, role='OWNER')
    channel_b = YouTubeChannel.objects.create(
        organization=org_b,
        channel_id='UC_TEST_BETA_202',
        title='Beta Gaming Network',
        subscriber_count=3200,
        view_count=120000,
        video_count=15,
        human_approval_required=True,
        is_active=True
    )
    client_b = APIClient()
    client_b.force_authenticate(user=user_b)
    client_b.defaults['HTTP_X_ORGANIZATION_ID'] = str(org_b.id)

    return {
        'user': user,
        'org': org,
        'channel': channel,
        'client': client,
        'user_b': user_b,
        'org_b': org_b,
        'channel_b': channel_b,
        'client_b': client_b
    }


@pytest.mark.django_db
class TestChannelIntelligenceEngine:

    def test_channel_intelligence_report_generation(self, intelligence_setup):
        channel = intelligence_setup['channel']
        engine = ChannelIntelligenceEngine()
        report = engine.generate_report(channel=channel, reporting_period_days=28)

        assert report is not None
        assert report.channel == channel
        assert report.organization == channel.organization
        assert report.reporting_period_days == 28
        assert report.data_origin in ['LIVE_YOUTUBE_API', 'SYNTHETIC_HEURISTIC_SIMULATION']
        assert 'LIMITATION' in report.limitations.upper() or len(report.limitations) > 20
        assert report.confidence_level in ['HIGH', 'MEDIUM', 'LOW', 'INSUFFICIENT_DATA']
        assert isinstance(report.top_performing_videos, list)
        assert isinstance(report.summary_findings, list)
        assert 'long_form' in report.shorts_vs_longform

    def test_content_performance_evaluation(self, intelligence_setup):
        channel = intelligence_setup['channel']
        evaluator = ContentPerformanceIntelligence()
        analysis = evaluator.analyze_video(channel=channel, title='Advanced Python Microservices 2026')

        assert analysis is not None
        assert analysis.channel == channel
        assert analysis.title == 'Advanced Python Microservices 2026'
        assert analysis.avg_view_percentage > 0.0
        assert analysis.avg_view_duration_seconds > 0.0
        assert analysis.ctr_percent > 0.0
        assert '0s_hook' in analysis.retention_curve_summary
        assert len(analysis.insights) > 0

    def test_topic_opportunity_discovery_and_deduplication(self, intelligence_setup):
        channel = intelligence_setup['channel']
        discovery = IntelligentTopicDiscoveryEngine()

        # First pass
        topics_first = discovery.discover_opportunities(channel=channel, limit=3)
        assert len(topics_first) == 3
        assert topics_first[0].opportunity_score >= 0.0
        assert topics_first[0].channel == channel

        # Second pass to test deduplication
        topics_second = discovery.discover_opportunities(channel=channel, limit=3)
        # Should not duplicate existing active titles
        for t in topics_second:
            assert TopicOpportunity.objects.filter(channel=channel, title=t.title).count() == 1

    def test_topic_opportunity_conversion_to_draft(self, intelligence_setup):
        channel = intelligence_setup['channel']
        client = intelligence_setup['client']

        opportunity = TopicOpportunity.objects.create(
            organization=channel.organization,
            channel=channel,
            title='Autonomous Agentic Workflows Architecture Guide',
            description='Deep dive blueprint for production multi-agent systems.',
            target_audience='AI Architecture',
            content_format='LONG_FORM',
            opportunity_score=89.5,
            status='DISCOVERED'
        )

        url = f"/api/v1/intelligence/topics/{opportunity.id}/convert/"
        response = client.post(url, {})
        assert response.status_code == 201

        opportunity.refresh_from_db()
        assert opportunity.status == 'CONVERTED_TO_DRAFT'
        assert opportunity.converted_draft is not None
        assert opportunity.converted_draft.title == opportunity.title
        assert opportunity.converted_draft.status == 'DRAFT'

        # Verify closed-loop recommendation memory created
        rec = RecommendationOutcome.objects.filter(recommendation_id=f"topic-opp-{opportunity.id}").first()
        assert rec is not None
        assert rec.channel == channel
        assert rec.implemented_draft == opportunity.converted_draft

    def test_strategy_recommendations_and_series_planning(self, intelligence_setup):
        channel = intelligence_setup['channel']

        # Ensure an opportunity exists for series synthesis
        discovery = IntelligentTopicDiscoveryEngine()
        discovery.discover_opportunities(channel=channel, limit=1)

        optimizer = StrategyOptimizationEngine()
        recs = optimizer.generate_strategy_recommendations(channel=channel)

        assert len(recs) >= 1
        series_rec = next((r for r in recs if r.recommendation_type == 'SERIES_CREATION'), None)
        assert series_rec is not None
        assert len(series_rec.opportunities) >= 2
        assert series_rec.recommended_direction != ''

    def test_title_and_thumbnail_evaluations(self, intelligence_setup):
        engine = TitleThumbnailIntelligenceEngine()

        # Title analysis
        title_res = engine.analyze_title("10 Secret Tricks to Scale Python SaaS In 2026")
        assert title_res['character_count'] > 0
        assert title_res['length_score'] >= 0.0
        assert len(title_res['alternative_titles']) == 3

        # Thumbnail analysis
        thumb_res = engine.analyze_thumbnail_image("non_existent_mock_thumb.png")
        assert 'available' in thumb_res or 'aspect_ratio' in thumb_res

    def test_controlled_optimization_experiments(self, intelligence_setup):
        channel = intelligence_setup['channel']
        engine = TitleThumbnailIntelligenceEngine()

        exp = engine.create_title_experiment(
            channel=channel,
            draft=None,
            control_title='How to Use LangGraph for Multi-Agent Workflows',
            variant_titles=['I Built an Autonomous AI Team with LangGraph']
        )

        assert exp.status == 'DRAFT'
        assert exp.variants.count() == 2

        # Record higher CTR on candidate
        v = exp.variants.filter(is_control=False).first()
        v.measured_ctr = 8.5
        v.measured_impressions = 1200
        v.save()

        # Conclude experiment
        concluded = engine.conclude_experiment(str(exp.id))
        assert concluded.status == 'CONCLUDED'
        assert concluded.winning_variant != ''
        assert 'Winner' in concluded.conclusion

    def test_publishing_time_intelligence(self, intelligence_setup):
        channel = intelligence_setup['channel']
        pub_engine = PublishingTimeIntelligence()
        result = pub_engine.analyze_publishing_windows(channel=channel)

        assert result['channel_id'] == str(channel.id)
        assert len(result['recommended_windows']) >= 2
        assert 'limitations' in result
        assert 'Statistical Note' in result['limitations']

    def test_closed_loop_memory_and_adaptive_weights(self, intelligence_setup):
        channel = intelligence_setup['channel']
        learning = AutonomousLearningEngine()

        # 1. Record recommendation
        rec_id = "rec-test-hook-01"
        rec = learning.record_recommendation(
            channel=channel,
            recommendation_id=rec_id,
            recommendation_type='HOOK_OPTIMIZATION',
            payload={'target_hook_seconds': 15},
            supporting_evidence=[{'drop_off_at': 22}],
            confidence=0.88
        )
        assert rec.recommendation_id == rec_id

        # 2. Record human decision
        decided = learning.record_user_decision(rec_id, 'ACCEPTED', notes='Implemented in draft script.')
        assert decided.user_decision == 'ACCEPTED'

        # Link draft to set implementation_status = IMPLEMENTED
        draft1 = VideoDraft.objects.create(
            organization=channel.organization,
            channel=channel,
            title='Draft 1 with Optimized Hook',
            status='DRAFT'
        )
        learning.link_implemented_draft(rec_id, draft1)

        # 3. Post-implementation outcome evaluation
        evaluated = learning.evaluate_recommendation_outcome(
            rec_id,
            current_metrics={'watch_time_lift_percent': 16.5}
        )
        assert evaluated.outcome == 'IMPROVED'

        # 4. Record a second improved outcome to satisfy min_sample_size >= 2
        rec_id_2 = "rec-test-hook-02"
        draft2 = VideoDraft.objects.create(
            organization=channel.organization,
            channel=channel,
            title='Draft 2 with Optimized Hook',
            status='DRAFT'
        )
        learning.record_recommendation(channel, rec_id_2, 'HOOK_OPTIMIZATION', {}, [], 0.9)
        learning.record_user_decision(rec_id_2, 'ACCEPTED')
        learning.link_implemented_draft(rec_id_2, draft2)
        learning.evaluate_recommendation_outcome(rec_id_2, {'watch_time_lift_percent': 12.0})

        # 5. Adaptive weight update
        adjustments = learning.update_adaptive_weights(channel)
        assert len(adjustments) > 0

        # 6. Reset adaptive weights
        reset_w = learning.reset_adaptive_weights(channel)
        assert reset_w['demand_weight'] == 0.35
        assert reset_w['baseline_weight'] == 1.0

    def test_multichannel_comparison_and_strict_tenant_isolation(self, intelligence_setup):
        org = intelligence_setup['org']
        channel_a = intelligence_setup['channel']
        client_a = intelligence_setup['client']

        org_b = intelligence_setup['org_b']
        channel_b = intelligence_setup['channel_b']
        client_b = intelligence_setup['client_b']

        # Add second channel to Org A
        channel_a2 = YouTubeChannel.objects.create(
            organization=org,
            channel_id='UC_TEST_INTEL_102',
            title='Autonomous Data Lab',
            subscriber_count=5200,
            view_count=310000,
            video_count=20,
            human_approval_required=True,
            is_active=True
        )

        engine = MultiChannelIntelligenceEngine()
        comparison = engine.compare_channels(organization=org)
        assert comparison['channel_count'] == 2
        assert len(comparison['channels']) == 2
        chan_ids = [c['channel_id'] for c in comparison['channels']]
        assert str(channel_a.id) in chan_ids
        assert str(channel_a2.id) in chan_ids
        # Tenant B channel must NOT be in Org A comparison
        assert str(channel_b.id) not in chan_ids

        # API isolation: Client A accessing Client B channel reports must return 404/403
        res = client_a.get(f"/api/v1/intelligence/report/?channel_id={channel_b.id}")
        assert res.status_code in [404, 403]

        # API isolation: Client B accessing Client A topics must return 404/403
        opp_a = TopicOpportunity.objects.create(
            organization=org,
            channel=channel_a,
            title='Private Org A Secret Topic',
            opportunity_score=95.0
        )
        res_b = client_b.post(f"/api/v1/intelligence/topics/{opp_a.id}/convert/", {})
        assert res_b.status_code in [404, 403]

    def test_intelligence_langgraph_orchestration(self, intelligence_setup):
        channel = intelligence_setup['channel']
        graph = create_intelligence_graph()

        initial_state = {
            'channel_id': str(channel.id),
            'organization_id': str(channel.organization.id),
            'reporting_period_days': 28,
            'iteration_count': 0,
            'channel_diagnostics': None,
            'performance_evaluations': None,
            'topic_opportunities': None,
            'strategy_recommendations': None,
            'result': None,
            'error': None
        }

        output_state = graph.invoke(initial_state)

        assert output_state is not None
        assert output_state['result'] is not None
        res = output_state['result']

        # Enforce strict human approval and no auto publish invariants
        assert res['requires_human_approval'] is True
        assert res['can_auto_publish'] is False
        assert res['channel_id'] == str(channel.id)
        assert len(res['topic_opportunities']) > 0
        assert len(res['strategy_recommendations']) > 0
        assert output_state['iteration_count'] <= 10
