from rest_framework import serializers
from .models import (
    ChannelIntelligenceReport,
    ContentPerformanceAnalysis,
    TopicOpportunity,
    StrategyRecommendation,
    OptimizationExperiment,
    ExperimentVariant,
    RecommendationOutcome,
    LearningAdjustment
)

class ChannelIntelligenceReportSerializer(serializers.ModelSerializer):
    channel_title = serializers.CharField(source='channel.title', read_only=True)

    class Meta:
        model = ChannelIntelligenceReport
        fields = [
            'id', 'channel', 'channel_title', 'reporting_period_days', 'start_date', 'end_date',
            'data_origin', 'data_completeness_score', 'sample_size_videos', 'sample_size_comments',
            'confidence_level', 'top_performing_videos', 'low_performing_videos', 'content_patterns',
            'retention_diagnostics', 'shorts_vs_longform', 'publishing_frequency', 'summary_findings',
            'limitations', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class ContentPerformanceAnalysisSerializer(serializers.ModelSerializer):
    channel_title = serializers.CharField(source='channel.title', read_only=True)

    class Meta:
        model = ContentPerformanceAnalysis
        fields = [
            'id', 'channel', 'channel_title', 'video_draft', 'youtube_video_id', 'title',
            'video_format', 'category', 'published_at', 'views', 'watch_time_minutes',
            'avg_view_duration_seconds', 'avg_view_percentage', 'ctr_percent', 'likes',
            'comments', 'shares', 'retention_curve_summary', 'insights', 'data_origin',
            'confidence_level', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']


class TopicOpportunitySerializer(serializers.ModelSerializer):
    channel_title = serializers.CharField(source='channel.title', read_only=True)

    class Meta:
        model = TopicOpportunity
        fields = [
            'id', 'channel', 'channel_title', 'title', 'description', 'target_audience',
            'search_intent', 'content_format', 'audience_demand_evidence', 'competition_evidence',
            'channel_relevance_score', 'estimated_production_effort', 'opportunity_score',
            'confidence_level', 'status', 'converted_draft', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']


class StrategyRecommendationSerializer(serializers.ModelSerializer):
    channel_title = serializers.CharField(source='channel.title', read_only=True)

    class Meta:
        model = StrategyRecommendation
        fields = [
            'id', 'channel', 'channel_title', 'title', 'recommendation_type', 'current_situation',
            'key_findings', 'opportunities', 'risks', 'recommended_direction',
            'proposed_experiments', 'expected_outcomes', 'evaluation_period_days',
            'status', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']


class ExperimentVariantSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExperimentVariant
        fields = [
            'id', 'experiment', 'variant_label', 'title_text', 'thumbnail_url_or_path',
            'format_or_schedule_details', 'is_control', 'measured_impressions',
            'measured_clicks', 'measured_views', 'measured_ctr', 'measured_watch_time'
        ]
        read_only_fields = ['id']


class OptimizationExperimentSerializer(serializers.ModelSerializer):
    channel_title = serializers.CharField(source='channel.title', read_only=True)
    variants = ExperimentVariantSerializer(many=True, read_only=True)

    class Meta:
        model = OptimizationExperiment
        fields = [
            'id', 'channel', 'channel_title', 'video_draft', 'experiment_type', 'hypothesis',
            'success_metric', 'start_date', 'end_date', 'measurement_period_days',
            'status', 'conclusion', 'winning_variant', 'variants', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']


class RecommendationOutcomeSerializer(serializers.ModelSerializer):
    channel_title = serializers.CharField(source='channel.title', read_only=True)

    class Meta:
        model = RecommendationOutcome
        fields = [
            'id', 'recommendation_id', 'channel', 'channel_title', 'recommendation_type',
            'original_recommendation', 'supporting_evidence', 'confidence', 'user_decision',
            'implementation_status', 'implemented_draft', 'evaluation_window_days',
            'baseline_metrics', 'post_implementation_metrics', 'outcome', 'notes', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']


class LearningAdjustmentSerializer(serializers.ModelSerializer):
    channel_title = serializers.CharField(source='channel.title', read_only=True)

    class Meta:
        model = LearningAdjustment
        fields = [
            'id', 'channel', 'channel_title', 'feature_name', 'default_weight',
            'current_weight', 'sample_count', 'adjustment_rationale',
            'is_adaptive_enabled', 'last_adjusted_at'
        ]
        read_only_fields = ['id', 'last_adjusted_at']
