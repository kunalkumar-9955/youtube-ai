from rest_framework import serializers
from apps.audience_intelligence.models import AudienceInsight, AudienceQuestion, ContentDemandSignal

class AudienceInsightSerializer(serializers.ModelSerializer):
    class Meta:
        model = AudienceInsight
        fields = [
            'id', 'channel', 'sample_size', 'timeframe_days',
            'positive_percentage', 'negative_percentage', 'neutral_percentage',
            'common_concerns', 'popular_requests', 'audience_interests', 'calculated_at'
        ]


class AudienceQuestionSerializer(serializers.ModelSerializer):
    class Meta:
        model = AudienceQuestion
        fields = [
            'id', 'channel', 'question_text', 'frequency', 'related_video_title',
            'suggested_answer', 'confidence', 'supporting_comment_ids', 'status',
            'created_at'
        ]


class ContentDemandSignalSerializer(serializers.ModelSerializer):
    is_converted = serializers.SerializerMethodField()

    class Meta:
        model = ContentDemandSignal
        fields = [
            'id', 'channel', 'requested_topic', 'mention_count', 'demand_score',
            'suggested_format', 'problem_statement', 'converted_to_topic',
            'is_converted', 'created_at'
        ]

    def get_is_converted(self, obj) -> bool:
        return bool(obj.converted_to_topic)

