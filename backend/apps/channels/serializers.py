from rest_framework import serializers
from .models import YouTubeChannel, VideoDraft
from apps.accounts.models import Organization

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
        read_only_fields = ['id', 'created_at', 'updated_at', 'human_approval_required']

    def validate_organization(self, value):
        user = self.context['request'].user
        if not user.is_authenticated:
            raise serializers.ValidationError("Authentication required.")
        if not user.is_superuser:
            if not user.memberships.filter(organization=value).exists():
                raise serializers.ValidationError("You do not have access to this organization.")
        return value


class VideoDraftSerializer(serializers.ModelSerializer):
    organization_name = serializers.CharField(source='organization.name', read_only=True)
    channel_title = serializers.CharField(source='channel.title', read_only=True)
    approver_username = serializers.CharField(source='approved_by.username', read_only=True)
    latest_script_version_id = serializers.SerializerMethodField()
    script_format = serializers.SerializerMethodField()
    estimated_duration_sec = serializers.SerializerMethodField()

    def _get_latest_script(self, obj):
        if hasattr(obj, '_prefetched_objects_cache') and 'script_versions' in obj._prefetched_objects_cache:
            versions = sorted(obj.script_versions.all(), key=lambda s: s.version_number, reverse=True)
            return versions[0] if versions else None
        return obj.script_versions.order_by('-version_number').first()

    def get_latest_script_version_id(self, obj):
        sv = self._get_latest_script(obj)
        return str(sv.id) if sv else None

    def get_script_format(self, obj):
        sv = self._get_latest_script(obj)
        return sv.format if sv else None

    def get_estimated_duration_sec(self, obj):
        sv = self._get_latest_script(obj)
        return sv.estimated_duration_sec if sv else None

    class Meta:
        model = VideoDraft
        fields = [
            'id',
            'organization',
            'organization_name',
            'channel',
            'channel_title',
            'title',
            'script',
            'description',
            'tags',
            'status',
            'parent_draft',
            'latest_script_version_id',
            'script_format',
            'estimated_duration_sec',
            'quality_score',
            'quality_breakdown',
            'detected_issues',
            'content_hash',
            'video_file_path',
            'video_file_hash',
            'approved_script_version',
            'approved_by',
            'approver_username',
            'approved_at',
            'rejection_reason',
            'created_at',
            'updated_at',
        ]
        read_only_fields = [
            'id',
            'organization',
            'status',
            'parent_draft',
            'quality_score',
            'quality_breakdown',
            'detected_issues',
            'content_hash',
            'video_file_hash',
            'approved_script_version',
            'approved_by',
            'approved_at',
            'rejection_reason',
            'created_at',
            'updated_at',
        ]

    def validate_channel(self, value):
        user = self.context['request'].user
        if not user.is_authenticated:
            raise serializers.ValidationError("Authentication required.")
        if not user.is_superuser:
            if not user.memberships.filter(organization=value.organization).exists():
                raise serializers.ValidationError("Target channel belongs to an unauthorized workspace.")
        return value

    def create(self, validated_data):
        # Automatically inherit the channel's organization
        channel = validated_data['channel']
        validated_data['organization'] = channel.organization
        return super().create(validated_data)
