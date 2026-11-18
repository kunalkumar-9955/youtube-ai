import logging
from celery import shared_task
from apps.channels.models import YouTubeChannel
from apps.audience_intelligence.services.sentiment_analyzer import AudienceSentimentAnalyzer
from apps.audience_intelligence.services.faq_clustering_service import FAQClusteringService
from apps.audience_intelligence.services.content_demand_service import ContentDemandService

logger = logging.getLogger(__name__)

@shared_task(bind=True, max_retries=3)
def compute_audience_intelligence_task(self, channel_id: str, organization_id: str):
    """
    Computes sentiment metrics, FAQ clusters, and demand signals for a channel.
    """
    try:
        channel = YouTubeChannel.objects.get(id=channel_id, organization_id=organization_id)
        sentiment_analyzer = AudienceSentimentAnalyzer()
        faq_service = FAQClusteringService()
        demand_service = ContentDemandService()

        insight = sentiment_analyzer.analyze_channel_sentiment(channel)
        faqs = faq_service.cluster_channel_questions(channel)
        signals = demand_service.analyze_demand_signals(channel)

        return {
            'status': 'SUCCESS',
            'channel_id': str(channel.id),
            'sample_size': insight.sample_size,
            'faqs_count': len(faqs),
            'demand_signals_count': len(signals)
        }
    except Exception as exc:
        logger.error("Error computing audience intelligence: %s", str(exc))
        raise self.retry(exc=exc, countdown=60)

