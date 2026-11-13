from rest_framework import serializers
from .models import ResearchTopic, ResearchSource, ContentIdea, ScriptVersion

class ResearchSourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = ResearchSource
        fields = ['id', 'source_type', 'channel_title', 'title', 'url', 'view_count', 'relevance_score', 'published_at']

class ContentIdeaSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContentIdea
        fields = ['id', 'title', 'format', 'audience_profile', 'content_angle', 'hook', 'estimated_duration_sec', 'rationale', 'is_selected', 'created_at']

class ResearchTopicSerializer(serializers.ModelSerializer):
    sources = ResearchSourceSerializer(many=True, read_only=True)
    ideas = ContentIdeaSerializer(many=True, read_only=True)
    organization_name = serializers.CharField(source='organization.name', read_only=True)

    class Meta:
        model = ResearchTopic
        fields = [
            'id',
            'organization',
            'organization_name',
            'title',
            'category',
            'relevance_score',
            'target_language',
            'status',
            'sources',
            'ideas',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

class ScriptVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ScriptVersion
        fields = ['id', 'draft', 'version_number', 'language', 'format', 'hook', 'storyline', 'scene_breakdown', 'full_script_text', 'call_to_action', 'created_at']
        read_only_fields = ['id', 'created_at']

class WorkflowTriggerSerializer(serializers.Serializer):
    topic = serializers.CharField(max_length=255)
    organization_id = serializers.UUIDField(required=False)
    language = serializers.ChoiceField(choices=['en', 'hi'], default='en')
    async_execution = serializers.BooleanField(default=False)

