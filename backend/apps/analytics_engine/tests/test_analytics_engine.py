import pytest
from rest_framework.test import APIClient
from apps.accounts.models import Organization, Membership
from apps.channels.models import YouTubeChannel
from apps.analytics_engine.models import AnalyticsSnapshot
from apps.analytics_engine.services.analytics_collector import YouTubeAnalyticsCollector
from apps.analytics_engine.services.trends_calculator import AnalyticsTrendsCalculator
from apps.analytics_engine.services.ai_analytics_assistant import AIAnalyticsAssistant

@pytest.fixture
def analytics_test_setup(db, django_user_model):
    user = django_user_model.objects.create_user(username='analyticsuser', password='password123')
    org = Organization.objects.create(name='Analytics Org', slug='analytics-org')
    Membership.objects.create(user=user, organization=org, role='OWNER')
    channel = YouTubeChannel.objects.create(
        organization=org,
        channel_id='UC_analytics_test_01',
        title='Tech Channel',
        subscriber_count=5000,
        view_count=100000,
        video_count=20
    )
    client = APIClient()
    client.force_authenticate(user=user)
    return {'user': user, 'org': org, 'channel': channel, 'client': client}

@pytest.mark.django_db
class TestAnalyticsEngine:

    def test_analytics_collector_and_synthetic_tag(self, analytics_test_setup):
        channel = analytics_test_setup['channel']
        collector = YouTubeAnalyticsCollector()
        
        snapshot = collector.collect_analytics(channel, date_range_code='28D')
        assert snapshot is not None
        assert snapshot.total_views > 0
        assert snapshot.date_range == '28D'
        assert snapshot.traffic_sources is not None
        # Must clearly reflect origin
        assert snapshot.is_synthetic is True
        assert snapshot.source_api == 'OFFLINE_HEURISTIC_ESTIMATION'

    def test_trends_calculator(self, analytics_test_setup):
        channel = analytics_test_setup['channel']
        collector = YouTubeAnalyticsCollector()
        snapshot = collector.collect_analytics(channel, date_range_code='28D')
        
        calc = AnalyticsTrendsCalculator()
        trends = calc.compute_trends(snapshot)
        assert 'metrics' in trends
        assert 'views' in trends['metrics']
        assert 'growth_percentage' in trends['metrics']['views']
        assert trends['metrics']['views']['direction'] in ['UP', 'DOWN']

    def test_ai_analytics_assistant_evidence_citation(self, analytics_test_setup):
        channel = analytics_test_setup['channel']
        collector = YouTubeAnalyticsCollector()
        snapshot = collector.collect_analytics(channel, date_range_code='28D')
        calc = AnalyticsTrendsCalculator()
        trends = calc.compute_trends(snapshot)

        assistant = AIAnalyticsAssistant()
        insights = assistant.generate_insights(trends, channel.title)
        assert 'recommendations' in insights
        assert len(insights['recommendations']) >= 2
        for rec in insights['recommendations']:
            assert 'evidence' in rec
            assert 'finding' in rec
            assert 'action' in rec
        assert 'disclaimer' in insights

    def test_analytics_api_endpoints(self, analytics_test_setup):
        client = analytics_test_setup['client']
        channel = analytics_test_setup['channel']

        # Status check
        status_res = client.get('/api/v1/analytics/status/')
        assert status_res.status_code == 200
        assert status_res.data['free_first_guarantee'] is True

        # Dashboard post
        dash_res = client.post('/api/v1/analytics/dashboard/', {
            'channel_id': str(channel.id),
            'date_range': '28D'
        }, format='json')
        assert dash_res.status_code == 200
        assert 'snapshot' in dash_res.data
        assert 'trends' in dash_res.data
        assert 'daily_chart' in dash_res.data

        # AI Insights post
        ai_res = client.post('/api/v1/analytics/insights/', {
            'channel_id': str(channel.id),
            'date_range': '28D'
        }, format='json')
        assert ai_res.status_code == 200
        assert 'recommendations' in ai_res.data

