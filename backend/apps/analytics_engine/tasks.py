import logging
from celery import shared_task
from apps.channels.models import YouTubeChannel
from .services.analytics_collector import YouTubeAnalyticsCollector

logger = logging.getLogger('tubepilot.tasks.analytics')

@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def collect_channel_analytics_task(self, channel_id: str, date_range: str = '28D'):
    """
    Asynchronously collects YouTube analytics reports and updates daily metrics.
    """
    logger.info("Executing collect_channel_analytics_task for channel: %s (%s)", channel_id, date_range)
    try:
        channel = YouTubeChannel.objects.get(id=channel_id)
        collector = YouTubeAnalyticsCollector()
        snapshot = collector.collect_analytics(channel, date_range_code=date_range)
        return {
            "status": "SUCCESS",
            "channel_id": channel_id,
            "snapshot_id": str(snapshot.id),
            "total_views": snapshot.total_views,
            "is_synthetic": snapshot.is_synthetic
        }
    except YouTubeChannel.DoesNotExist:
        logger.error("Channel %s not found", channel_id)
        return {"status": "FAILED", "error": "Channel not found"}
    except Exception as exc:
        logger.exception("Error collecting analytics for channel %s: %s", channel_id, exc)
        raise self.retry(exc=exc)

