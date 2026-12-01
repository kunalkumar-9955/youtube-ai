from rest_framework import serializers
from .models import ResearchTopic, ResearchSource, ContentIdea, ScriptVersion

class ResearchSourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = ResearchSource
        fields = [
            'id', 'source_type', 'channel_title', 'title', 'url',
            'view_count', 'relevance_score', 'published_at',
            'retrieval_date', 'supporting_claims', 'is_verified_source'
        ]

class ContentIdeaSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContentIdea
        fields = [
            'id', 'title', 'format', 'audience_profile', 'content_angle',
            'hook', 'estimated_duration_sec', 'rationale', 'is_selected', 'created_at'
        ]

class ResearchTopicSerializer(serializers.ModelSerializer):
    sources = ResearchSourceSerializer(many=True, read_only=True)
    ideas = ContentIdeaSerializer(many=True, read_only=True)
    organization_name = serializers.CharField(source='organization.name', read_only=True)

    class Meta:
        model = ResearchTopic
        fields = [
            'id', 'organization', 'organization_name', 'title', 'category',
            'relevance_score', 'target_language', 'status', 'sources', 'ideas',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

class ScriptVersionSerializer(serializers.ModelSerializer):
    draft_status = serializers.CharField(source='draft.status', read_only=True)
    draft_title = serializers.CharField(source='draft.title', read_only=True)
    parent_draft = serializers.UUIDField(source='draft.parent_draft_id', read_only=True)

    class Meta:
        model = ScriptVersion
        fields = [
            'id', 'draft', 'draft_title', 'draft_status', 'parent_draft', 'parent_version',
            'version_number', 'title', 'language', 'format', 'hook', 'storyline',
            'content_points', 'sources_notes', 'scene_breakdown',
            'full_script_text', 'call_to_action', 'estimated_duration_sec', 'word_count',
            'pronunciation_notes', 'music_mood', 'quality_score', 'quality_breakdown',
            'detected_issues', 'defect_flags', 'quality_status', 'voice_readiness',
            'visual_readiness', 'provenance', 'generation_metadata', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']

class WorkflowTriggerSerializer(serializers.Serializer):
    topic = serializers.CharField(max_length=255)
    organization_id = serializers.UUIDField(required=False)
    language = serializers.ChoiceField(choices=['en', 'hi'], default='en')
    target_format = serializers.ChoiceField(choices=['SHORTS', 'LONG_FORM'], required=False, allow_null=True)
    async_execution = serializers.BooleanField(default=False)
    parent_draft_id = serializers.UUIDField(required=False, allow_null=True)
