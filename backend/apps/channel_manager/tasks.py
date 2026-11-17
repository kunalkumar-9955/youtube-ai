import logging
from celery import shared_task
from apps.channels.models import YouTubeChannel
from .services.channel_sync_service import ChannelSyncService

logger = logging.getLogger('tubepilot.tasks.channel_manager')

@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def sync_channel_metrics_task(self, channel_id: str):
    """
    Asynchronously synchronizes live or cached channel metrics and statistics.
    """
    logger.info("Executing sync_channel_metrics_task for channel: %s", channel_id)
    try:
        channel = YouTubeChannel.objects.get(id=channel_id)
        service = ChannelSyncService()
        result = service.sync_channel(channel)
        return {
            "status": "SUCCESS",
            "channel_id": channel_id,
            "result": result
        }
    except YouTubeChannel.DoesNotExist:
        logger.error("Channel %s not found", channel_id)
        return {"status": "FAILED", "error": "Channel not found"}
    except Exception as exc:
        logger.exception("Error syncing channel %s: %s", channel_id, exc)
        raise self.retry(exc=exc)

