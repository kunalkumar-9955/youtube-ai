import logging
from celery import shared_task
from apps.channels.models import YouTubeChannel
from apps.community_manager.models import CommunityComment
from apps.community_manager.services.comment_collector import CommentCollectionService
from apps.community_manager.services.comment_classifier import CommentClassificationService
from apps.community_manager.services.reply_generator import SmartReplyGeneratorService

logger = logging.getLogger(__name__)

@shared_task(bind=True, max_retries=3)
def sync_channel_comments_task(self, channel_id: str, organization_id: str):
    """
    Asynchronous task collecting comments for a channel.
    """
    try:
        channel = YouTubeChannel.objects.get(id=channel_id, organization_id=organization_id)
        collector = CommentCollectionService()
        result = collector.collect_channel_comments(channel)
        logger.info("Successfully synced comments for channel %s: %s", channel.title, result)
        return result
    except Exception as exc:
        logger.error("Failed to sync comments: %s", str(exc))
        raise self.retry(exc=exc, countdown=60)


@shared_task(bind=True, max_retries=3)
def process_community_intelligence_task(self, channel_id: str, organization_id: str):
    """
    Classifies unclassified comments and generates reply drafts for questions/suggestions.
    """
    try:
        channel = YouTubeChannel.objects.get(id=channel_id, organization_id=organization_id)
        classifier = CommentClassificationService()
        generator = SmartReplyGeneratorService()
        
        unclassified = CommunityComment.objects.filter(
            channel=channel,
            organization_id=organization_id,
            classification__isnull=True
        )[:20]

        classified_count = 0
        drafts_generated = 0
        
        for comm in unclassified:
            clf = classifier.classify_comment(comm)
            classified_count += 1
            if clf.category in ['QUESTION', 'SUGGESTION', 'APPRECIATION']:
                drafts = generator.generate_reply_candidates(comm)
                drafts_generated += len(drafts)

        return {
            'status': 'SUCCESS',
            'channel_id': str(channel.id),
            'classified_count': classified_count,
            'drafts_generated': drafts_generated
        }
    except Exception as exc:
        logger.error("Error processing community intelligence: %s", str(exc))
        raise self.retry(exc=exc, countdown=60)

