from rest_framework import serializers
from apps.channels.models import YouTubeChannel
from .models import YouTubeOAuthConnection, ChannelSnapshot, ChannelConfig

class YouTubeOAuthConnectionSerializer(serializers.ModelSerializer):
    is_token_expired = serializers.ReadOnlyField()

    class Meta:
        model = YouTubeOAuthConnection
        fields = [
            'id', 'channel', 'google_account_email', 'token_expiry',
            'scopes', 'is_connected', 'last_sync_at', 'error_message',
            'is_token_expired', 'created_at', 'updated_at'
        ]
        # Strict security rule: Never expose raw or encrypted tokens in serializer
        read_only_fields = ['id', 'created_at', 'updated_at', 'is_token_expired']


class ChannelSnapshotSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChannelSnapshot
        fields = [
            'id', 'channel', 'subscriber_count', 'view_count', 'video_count',
            'snapshot_date', 'raw_statistics', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']


class ChannelConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChannelConfig
        fields = [
            'id', 'channel', 'target_audience', 'preferred_language',
            'content_categories', 'brand_identity', 'default_visibility',
            'default_video_format', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class OAuthInitInputSerializer(serializers.Serializer):
    channel_id = serializers.UUIDField()
    redirect_uri = serializers.URLField()


class OAuthCallbackInputSerializer(serializers.Serializer):
    code = serializers.CharField()
    state = serializers.CharField()
    redirect_uri = serializers.URLField()

