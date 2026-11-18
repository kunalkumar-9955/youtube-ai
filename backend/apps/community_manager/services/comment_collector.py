import logging
from typing import Dict, Any, List
from django.utils import timezone
from apps.channels.models import YouTubeChannel
from apps.community_manager.models import CommunityComment
from apps.channel_manager.services.oauth_service import YouTubeOAuthService

logger = logging.getLogger(__name__)

class CommentCollectionService:
    """
    Collects public YouTube comments for authorized channels via YouTube Data API v3.
    Includes rate-limit protection, pagination control, and offline fallback mode.
    """

    def __init__(self):
        self.oauth_service = YouTubeOAuthService()

    def collect_channel_comments(
        self,
        channel: YouTubeChannel,
        max_results: int = 20,
        video_id: str = None
    ) -> Dict[str, Any]:
        """
        Retrieves comments for a channel or specific video.
        """
        client = self.oauth_service.get_youtube_client(channel)
        
        if not client:
            logger.info("OAuth client unconfigured for channel %s; generating offline development comments", channel.title)
            return self._generate_offline_comments(channel, max_results, video_id)

        try:
            kwargs = {
                'part': 'snippet,replies',
                'maxResults': min(max_results, 50),
                'textFormat': 'plainText',
            }
            if video_id:
                kwargs['videoId'] = video_id
            else:
                kwargs['allThreadsRelatedToChannelId'] = channel.channel_id

            response = client.commentThreads().list(**kwargs).execute()
            items = response.get('items', [])
            saved_count = 0

            for item in items:
                top_comment = item.get('snippet', {}).get('topLevelComment', {}).get('snippet', {})
                comment_id = item.get('id')
                if not comment_id:
                    continue

                raw_text = top_comment.get('textDisplay', '')
                pub_time_str = top_comment.get('publishedAt')
                pub_time = timezone.now()
                if pub_time_str:
                    try:
                        from dateutil import parser
                        pub_time = parser.isoparse(pub_time_str)
                    except Exception:
                        pass

                comm_obj, created = CommunityComment.objects.update_or_create(
                    organization=channel.organization,
                    channel=channel,
                    comment_id=comment_id,
                    defaults={
                        'youtube_video_id': top_comment.get('videoId', video_id or ''),
                        'author_name': top_comment.get('authorDisplayName', 'Viewer')[:255],
                        'author_channel_id': top_comment.get('authorChannelId', {}).get('value', ''),
                        'author_profile_image': top_comment.get('authorProfileImageUrl', '')[:500],
                        'text': raw_text,
                        'like_count': top_comment.get('likeCount', 0),
                        'published_at': pub_time,
                        'moderation_status': 'PUBLISHED',
                    }
                )
                saved_count += 1

            return {
                'status': 'SUCCESS',
                'is_synthetic': False,
                'channel': channel.title,
                'comments_collected': saved_count,
                'total_fetched': len(items)
            }

        except Exception as e:
            logger.error("Failed to collect live YouTube comments: %s", str(e))
            return self._generate_offline_comments(channel, max_results, video_id, error=str(e))

    def _generate_offline_comments(
        self,
        channel: YouTubeChannel,
        max_results: int,
        video_id: str = None,
        error: str = None
    ) -> Dict[str, Any]:
        """
        Creates synthetic offline comment seeds for local testing and verification.
        """
        synthetic_samples = [
            ("Great explanation! Can you do a tutorial on Docker container optimization?", "Question", "ViewerDev"),
            ("Bahut accha video tha bhai, next video Kubernetes pe banana please!", "Suggestion", "RohanTech"),
            ("Sir I tried this but getting Permission Denied error on step 3. Any fix?", "Question", "CodingStudent"),
            ("Earn 5000 daily with crypto investment! WhatsApp +1234567890", "Spam", "FastCryptoEarn"),
            ("Loved the clean editing and pacing. Best tutorial on YouTube!", "Appreciation", "AlexM"),
            ("Audio was a bit low in the middle section, but overall great content.", "Complaint", "SoundGeek"),
            ("Are you open for sponsorship or collaboration? Please contact our agency.", "Business Inquiry", "BrandRep"),
            ("Dislike! You completely skipped the installation prerequisites.", "Negative", "CriticalCoder"),
        ]

        saved_count = 0
        now = timezone.now()
        from apps.channels.models import VideoDraft
        first_draft = VideoDraft.objects.filter(channel=channel).first()
        effective_video_id = video_id or (first_draft.video_file_hash[:11] if (first_draft and first_draft.video_file_hash) else "offline_sample_vid")

        for i, (text, cat, author) in enumerate(synthetic_samples[:max_results]):
            comm_id = f"synth_comm_{channel.id}_{i+1}"
            CommunityComment.objects.update_or_create(
                organization=channel.organization,
                channel=channel,
                comment_id=comm_id,
                defaults={
                    'youtube_video_id': effective_video_id,
                    'author_name': author,
                    'author_channel_id': f"synth_author_{i+1}",
                    'author_profile_image': 'https://placehold.co/100x100?text=User',
                    'text': text,
                    'like_count': (i * 3 + 2),
                    'published_at': now - timezone.timedelta(hours=i*4),
                    'moderation_status': 'PUBLISHED',
                    'is_spam_detected': (cat == 'Spam')
                }
            )
            saved_count += 1

        return {
            'status': 'SUCCESS_OFFLINE_SYNTHETIC',
            'is_synthetic': True,
            'channel': channel.title,
            'comments_collected': saved_count,
            'message': 'Synthetic comments populated for offline simulation',
            'api_error': error
        }
