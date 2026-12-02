from rest_framework import serializers
from .models import MediaAsset

class MediaAssetSerializer(serializers.ModelSerializer):
    class Meta:
        model = MediaAsset
        fields = [
            'id',
            'organization',
            'draft',
            'asset_type',
            'title',
            'file_path',
            'file_hash',
            'duration_sec',
            'file_size_bytes',
            'resolution',
            'mime_type',
            'source_metadata',
            'created_at',
        ]
        read_only_fields = ['id', 'file_hash', 'file_size_bytes', 'created_at']

class SynthesizeAudioRequestSerializer(serializers.Serializer):
    text = serializers.CharField(max_length=2000)
    language = serializers.ChoiceField(choices=['en', 'hi'], default='en')
    voice = serializers.CharField(max_length=128, required=False, allow_blank=True)
    force_offline = serializers.BooleanField(default=False)

class GenerateThumbnailRequestSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=255)
    format_type = serializers.ChoiceField(choices=['LONG_FORM', 'SHORTS'], default='LONG_FORM')
    theme = serializers.ChoiceField(choices=['RED_CYBER', 'ELECTRIC_BLUE', 'SUNSET_AMBER', 'OBSIDIAN_TECH'], default='RED_CYBER')
    badge_label = serializers.CharField(max_length=64, default='AI GUIDE')
    channel_name = serializers.CharField(max_length=128, default='TubePilot Studio')

class RenderVideoRequestSerializer(serializers.Serializer):
    draft_id = serializers.UUIDField()
    async_execution = serializers.BooleanField(default=True)
    force_offline_audio = serializers.BooleanField(default=False)
    force_offline_visuals = serializers.BooleanField(default=False)


class PreviewVisualsRequestSerializer(serializers.Serializer):
    draft_id = serializers.UUIDField()
    async_execution = serializers.BooleanField(default=False)
    force_offline_visuals = serializers.BooleanField(default=False)


class SceneVisualActionRequestSerializer(serializers.Serializer):
    draft_id = serializers.UUIDField()
    action = serializers.ChoiceField(choices=['regenerate', 'replace', 'accept_all', 'accept_scene'])
    scene_number = serializers.IntegerField(min_value=1, required=False, allow_null=True)
    custom_query = serializers.CharField(max_length=255, required=False, allow_blank=True, allow_null=True)
    force_offline_visuals = serializers.BooleanField(default=False)
    idempotency_key = serializers.CharField(max_length=128, required=False, allow_blank=True, allow_null=True)
    verified_subject = serializers.CharField(max_length=255, required=False, allow_blank=True, allow_null=True)

