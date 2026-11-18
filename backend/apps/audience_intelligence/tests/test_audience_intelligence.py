import pytest
from django.utils import timezone
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from apps.accounts.models import Organization, Membership
from apps.channels.models import YouTubeChannel
from apps.community_manager.models import CommunityComment, CommentClassification
from apps.audience_intelligence.models import AudienceInsight, AudienceQuestion, ContentDemandSignal
from apps.audience_intelligence.services.sentiment_analyzer import AudienceSentimentAnalyzer
from apps.audience_intelligence.services.faq_clustering_service import FAQClusteringService
from apps.audience_intelligence.services.content_demand_service import ContentDemandService
from apps.audience_intelligence.services.audience_dashboard_service import AudienceDashboardService

User = get_user_model()

@pytest.fixture
def audience_setup(db):
    user = User.objects.create_user(username='audience_lead', email='aud@tubepilot.io', password='TestPassword123!')
    org = Organization.objects.create(name='Audience Org', slug='audience-org')
    Membership.objects.create(user=user, organization=org, role='OWNER')
    channel = YouTubeChannel.objects.create(
        organization=org,
        channel_id='UC_TEST_AUD_456',
        title='DataOps Tech',
        human_approval_required=True
    )
    client = APIClient()
    client.force_authenticate(user=user)
    return {
        'user': user,
        'org': org,
        'channel': channel,
        'client': client
    }

@pytest.mark.django_db
class TestAudienceIntelligence:

    def test_sentiment_analysis_with_sample_disclosure(self, audience_setup):
        channel = audience_setup['channel']
        org = audience_setup['org']

        # Create 3 positive and 1 negative comments
        now = timezone.now()
        for i in range(3):
            comm = CommunityComment.objects.create(
                organization=org,
                channel=channel,
                comment_id=f"pos_{i}",
                text="Loved this tutorial, very helpful!",
                published_at=now
            )
            CommentClassification.objects.create(
                organization=org,
                comment=comm,
                category='APPRECIATION',
                confidence=0.9
            )

        neg_comm = CommunityComment.objects.create(
            organization=org,
            channel=channel,
            comment_id="neg_1",
            text="Audio was too quiet, could not hear step 4.",
            published_at=now
        )
        CommentClassification.objects.create(
            organization=org,
            comment=neg_comm,
            category='COMPLAINT',
            confidence=0.85,
            explanation="Audio level defect"
        )

        analyzer = AudienceSentimentAnalyzer()
        insight = analyzer.analyze_channel_sentiment(channel, timeframe_days=28)

        assert insight.sample_size == 4
        assert insight.timeframe_days == 28
        assert insight.positive_percentage == 75.0
        assert insight.negative_percentage == 25.0
        assert len(insight.common_concerns) > 0

    def test_faq_clustering(self, audience_setup):
        channel = audience_setup['channel']
        org = audience_setup['org']
        now = timezone.now()

        # Create 2 similar questions about docker
        for i in range(2):
            comm = CommunityComment.objects.create(
                organization=org,
                channel=channel,
                comment_id=f"q_docker_{i}",
                text=f"How do I setup Docker image optimization in production? {i}",
                published_at=now
            )
            CommentClassification.objects.create(
                organization=org,
                comment=comm,
                category='QUESTION',
                confidence=0.9
            )

        faq_service = FAQClusteringService()
        faqs = faq_service.cluster_channel_questions(channel)
        assert len(faqs) == 1
        assert faqs[0].frequency == 2
        assert len(faqs[0].supporting_comment_ids) == 2
        assert "docker" in faqs[0].suggested_answer.lower()

    def test_content_demand_signals_and_topic_conversion(self, audience_setup):
        channel = audience_setup['channel']
        org = audience_setup['org']
        user = audience_setup['user']
        now = timezone.now()

        comm = CommunityComment.objects.create(
            organization=org,
            channel=channel,
            comment_id="sugg_k8s_1",
            text="Please make a tutorial on Kubernetes cluster architecture for beginners!",
            published_at=now
        )
        CommentClassification.objects.create(
            organization=org,
            comment=comm,
            category='SUGGESTION',
            confidence=0.92
        )

        demand_service = ContentDemandService()
        signals = demand_service.analyze_demand_signals(channel)
        assert len(signals) == 1
        signal = signals[0]
        assert "Kubernetes" in signal.requested_topic
        assert signal.demand_score >= 50.0

        # Promote to ResearchTopic
        topic = demand_service.convert_signal_to_research_topic(str(signal.id), user)
        assert topic is not None
        assert topic.title == signal.requested_topic
        signal.refresh_from_db()
        assert signal.converted_to_topic == topic

    def test_audience_dashboard_summary(self, audience_setup):
        channel = audience_setup['channel']
        dashboard_service = AudienceDashboardService()
        summary = dashboard_service.get_dashboard_summary(channel, days=28)

        assert summary['channel_title'] == channel.title
        assert 'sentiment' in summary
        assert 'reply_rate_percentage' in summary
        assert isinstance(summary['top_faqs'], list)
        assert isinstance(summary['demand_signals'], list)

