from rest_framework import serializers
from .models import AnalyticsSnapshot, AnalyticsMetric

class AnalyticsSnapshotSerializer(serializers.ModelSerializer):
    class Meta:
        model = AnalyticsSnapshot
        fields = [
            'id', 'channel', 'date_range', 'start_date', 'end_date',
            'total_views', 'estimated_minutes_watched', 'average_view_duration_seconds',
            'average_view_percentage', 'subscribers_gained', 'subscribers_lost',
            'likes', 'comments', 'shares', 'impressions', 'impressions_ctr',
            'traffic_sources', 'geography', 'device_types', 'top_videos',
            'source_api', 'is_synthetic', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class AnalyticsMetricSerializer(serializers.ModelSerializer):
    class Meta:
        model = AnalyticsMetric
        fields = [
            'id', 'channel', 'metric_date', 'metric_name', 'metric_value',
            'source_api', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']


class QueryAnalyticsInputSerializer(serializers.Serializer):
    channel_id = serializers.UUIDField()
    date_range = serializers.ChoiceField(choices=['7D', '28D', '90D', 'CUSTOM'], default='28D')
    start_date = serializers.DateField(required=False, allow_null=True)
    end_date = serializers.DateField(required=False, allow_null=True)

