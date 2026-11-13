from rest_framework import serializers
from .models import YouTubeChannel

class YouTubeChannelSerializer(serializers.ModelSerializer):
    organization_name = serializers.CharField(source='organization.name', read_only=True)

    class Meta:
        model = YouTubeChannel
        fields = [
            'id',
            'organization',
            'organization_name',
            'channel_id',
            'title',
            'handle',
            'description',
            'custom_url',
            'thumbnail_url',
            'subscriber_count',
            'video_count',
            'view_count',
            'is_active',
            'sync_status',
            'human_approval_required',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
