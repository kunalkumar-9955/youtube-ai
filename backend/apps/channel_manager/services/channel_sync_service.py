from typing import Dict, Any, Optional
from datetime import date
from django.utils import timezone
import requests
from apps.channels.models import YouTubeChannel
from apps.channel_manager.models import YouTubeOAuthConnection, ChannelSnapshot
from .oauth_service import YouTubeOAuthService

class ChannelSyncService:
    """
    Synchronizes YouTube channel snippet, branding, and statistics
    via the official YouTube Data API v3.
    """

    API_BASE = "https://www.googleapis.com/youtube/v3/channels"

    def sync_channel(self, channel: YouTubeChannel) -> Dict[str, Any]:
        connection = getattr(channel, 'oauth_connection', None)
        token = None
        if connection and connection.is_connected:
            try:
                oauth_svc = YouTubeOAuthService()
                token = oauth_svc.get_valid_access_token(connection)
            except Exception as e:
                connection.error_message = f"Token retrieval error: {str(e)}"
                connection.save()

        # If token is available, query authenticated API
        if token:
            try:
                headers = {'Authorization': f'Bearer {token}'}
                params = {'part': 'snippet,statistics', 'mine': 'true'}
                resp = requests.get(self.API_BASE, headers=headers, params=params, timeout=8)
                if resp.status_code == 200:
                    data = resp.json()
                    items = data.get('items', [])
                    if items:
                        return self._apply_channel_data(channel, items[0], is_live=True)
            except Exception as e:
                pass

        # Offline or unauthenticated snapshot from current channel state
        snapshot, _ = ChannelSnapshot.objects.update_or_create(
            channel=channel,
            snapshot_date=date.today(),
            defaults={
                'organization': channel.organization,
                'subscriber_count': channel.subscriber_count,
                'view_count': channel.view_count,
                'video_count': channel.video_count,
                'raw_statistics': {
                    'origin': 'OFFLINE_CACHE',
                    'synced_at': timezone.now().isoformat()
                }
            }
        )
        return {
            'channel_id': channel.channel_id,
            'title': channel.title,
            'subscribers': channel.subscriber_count,
            'views': channel.view_count,
            'videos': channel.video_count,
            'is_live_sync': False,
            'snapshot_id': snapshot.id
        }

    def _apply_channel_data(self, channel: YouTubeChannel, yt_item: Dict[str, Any], is_live: bool) -> Dict[str, Any]:
        snippet = yt_item.get('snippet', {})
        stats = yt_item.get('statistics', {})

        yt_id = yt_item.get('id')
        if yt_id:
            channel.channel_id = yt_id

        channel.title = snippet.get('title', channel.title)
        channel.description = snippet.get('description', channel.description)
        channel.custom_url = snippet.get('customUrl', channel.custom_url)
        if snippet.get('customUrl'):
            channel.handle = snippet.get('customUrl')
        thumbnails = snippet.get('thumbnails', {})
        thumb = thumbnails.get('medium', {}).get('url') or thumbnails.get('default', {}).get('url')
        if thumb:
            channel.thumbnail_url = thumb

        channel.subscriber_count = int(stats.get('subscriberCount', channel.subscriber_count))
        channel.view_count = int(stats.get('viewCount', channel.view_count))
        channel.video_count = int(stats.get('videoCount', channel.video_count))
        channel.sync_status = 'CONNECTED'
        channel.save()

        # Record daily snapshot
        snapshot, _ = ChannelSnapshot.objects.update_or_create(
            channel=channel,
            snapshot_date=date.today(),
            defaults={
                'organization': channel.organization,
                'subscriber_count': channel.subscriber_count,
                'view_count': channel.view_count,
                'video_count': channel.video_count,
                'raw_statistics': stats
            }
        )

        return {
            'channel_id': channel.channel_id,
            'title': channel.title,
            'subscribers': channel.subscriber_count,
            'views': channel.view_count,
            'videos': channel.video_count,
            'is_live_sync': is_live,
            'snapshot_id': snapshot.id
        }

