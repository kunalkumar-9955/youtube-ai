from rest_framework import serializers
from .models import SEOAnalysis, CompetitorAnalysis

class SEOAnalysisSerializer(serializers.ModelSerializer):
    class Meta:
        model = SEOAnalysis
        fields = [
            'id', 'draft', 'topic_title', 'target_keywords', 'language',
            'video_format', 'title_suggestions', 'generated_description',
            'tags', 'hashtags', 'seo_score', 'score_breakdown', 'is_ai_generated',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class CompetitorAnalysisSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompetitorAnalysis
        fields = [
            'id', 'channel', 'competitor_channel_id', 'competitor_channel_name',
            'video_url', 'video_id', 'video_title', 'video_description',
            'view_count', 'category', 'published_at', 'insights',
            'data_origin', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class GenerateSEOPackageInputSerializer(serializers.Serializer):
    topic = serializers.CharField(max_length=255)
    script_summary = serializers.CharField(required=False, default='', allow_blank=True)
    language = serializers.ChoiceField(choices=['en', 'hi', 'hinglish'], default='en')
    video_format = serializers.ChoiceField(choices=['LONG_FORM', 'SHORTS'], default='LONG_FORM')
    channel_name = serializers.CharField(required=False, default='TubePilot AI Channel')
    category = serializers.CharField(required=False, default='Technology')
    draft_id = serializers.UUIDField(required=False, allow_null=True)


class CompetitorSearchInputSerializer(serializers.Serializer):
    url_or_id = serializers.CharField(max_length=512)
    channel_id = serializers.UUIDField(required=False, allow_null=True)

