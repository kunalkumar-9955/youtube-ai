from rest_framework import serializers
from apps.notifications.models import UserNotification, NotificationPreference

class UserNotificationSerializer(serializers.ModelSerializer):
    channel_title = serializers.CharField(source='channel.title', read_only=True)

    class Meta:
        model = UserNotification
        fields = [
            'id', 'channel', 'channel_title', 'category', 'priority',
            'title', 'message', 'action_url', 'is_read', 'read_at', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']


class NotificationPreferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationPreference
        fields = ['id', 'category', 'is_enabled', 'min_priority']

