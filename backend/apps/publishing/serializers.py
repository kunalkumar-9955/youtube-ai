from rest_framework import serializers
from .models import PublishingSchedule, PublishingApproval, UploadSession, PublishingAuditLog
from apps.channels.models import VideoDraft

class PublishingScheduleSerializer(serializers.ModelSerializer):
    draft_title = serializers.ReadOnlyField(source='draft.title')
    channel_title = serializers.ReadOnlyField(source='channel.title')

    class Meta:
        model = PublishingSchedule
        fields = [
            'id', 'draft', 'draft_title', 'channel', 'channel_title',
            'scheduled_time_utc', 'user_timezone', 'visibility', 'status',
            'created_by', 'cancellation_reason', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'created_by']


class PublishingApprovalSerializer(serializers.ModelSerializer):
    approver_username = serializers.ReadOnlyField(source='approver.username')
    draft_title = serializers.ReadOnlyField(source='draft.title')

    class Meta:
        model = PublishingApproval
        fields = [
            'id', 'draft', 'draft_title', 'approver', 'approver_username',
            'from_state', 'to_state', 'video_binary_hash', 'metadata_hash',
            'script_version', 'is_public_authorized', 'emergency_kill_switch_active',
            'notes', 'created_at'
        ]
        read_only_fields = ['id', 'created_at', 'approver']


class UploadSessionSerializer(serializers.ModelSerializer):
    draft_title = serializers.ReadOnlyField(source='draft.title')
    channel_title = serializers.ReadOnlyField(source='channel.title')

    class Meta:
        model = UploadSession
        fields = [
            'id', 'draft', 'draft_title', 'channel', 'channel_title',
            'youtube_video_id', 'bytes_uploaded', 'total_bytes',
            'visibility', 'status', 'retries_attempted', 'error_message',
            'completed_at', 'thumbnail_uploaded', 'created_at'
        ]
        # Never expose resumable upload token URI in public responses
        read_only_fields = ['id', 'created_at', 'completed_at']


class PublishingAuditLogSerializer(serializers.ModelSerializer):
    user_username = serializers.ReadOnlyField(source='user.username')
    draft_title = serializers.ReadOnlyField(source='draft.title')

    class Meta:
        model = PublishingAuditLog
        fields = [
            'id', 'event_type', 'draft', 'draft_title', 'user', 'user_username',
            'ip_address', 'details', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']


class ApproveDraftInputSerializer(serializers.Serializer):
    draft_id = serializers.UUIDField()
    script_version = serializers.IntegerField(required=False, allow_null=True)
    video_path = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    is_public_authorized = serializers.BooleanField(default=False)
    notes = serializers.CharField(required=False, default='', allow_blank=True)


class RejectDraftInputSerializer(serializers.Serializer):
    draft_id = serializers.UUIDField()
    reason = serializers.CharField(required=False, default='', allow_blank=True)


class ScheduleDraftInputSerializer(serializers.Serializer):
    draft_id = serializers.UUIDField()
    scheduled_time_utc = serializers.DateTimeField()
    user_timezone = serializers.CharField(default='UTC')
    visibility = serializers.ChoiceField(choices=['PRIVATE', 'UNLISTED', 'PUBLIC'], default='PRIVATE')


class UploadDraftInputSerializer(serializers.Serializer):
    draft_id = serializers.UUIDField()
    visibility = serializers.ChoiceField(choices=['PRIVATE', 'UNLISTED', 'PUBLIC'], default='PRIVATE')
    thumbnail_path = serializers.CharField(required=False, allow_blank=True, allow_null=True)


class KillSwitchInputSerializer(serializers.Serializer):
    draft_id = serializers.UUIDField()
    reason = serializers.CharField(default='Manual emergency stop')

