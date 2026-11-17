from django.db import models
from django.utils import timezone
from apps.core.models import BaseTenantModel
from apps.channels.models import YouTubeChannel

class AnalyticsSnapshot(BaseTenantModel):
    """
    Structured aggregate analytics report for an authorized channel over a specific window.
    Collects verified metrics from YouTube Analytics API.
    """
    RANGE_CHOICES = [
        ('7D', 'Last 7 Days'),
        ('28D', 'Last 28 Days'),
        ('90D', 'Last 90 Days'),
        ('CUSTOM', 'Custom Date Range'),
    ]

    channel = models.ForeignKey(
        YouTubeChannel,
        on_delete=models.CASCADE,
        related_name='analytics_snapshots'
    )
    date_range = models.CharField(max_length=16, choices=RANGE_CHOICES, default='28D')
    start_date = models.DateField(db_index=True)
    end_date = models.DateField(db_index=True)
    
    # Core performance metrics
    total_views = models.PositiveBigIntegerField(default=0)
    estimated_minutes_watched = models.FloatField(default=0.0)
    average_view_duration_seconds = models.FloatField(default=0.0)
    average_view_percentage = models.FloatField(default=0.0)
    
    # Audience & Engagement
    subscribers_gained = models.IntegerField(default=0)
    subscribers_lost = models.IntegerField(default=0)
    likes = models.IntegerField(default=0)
    comments = models.IntegerField(default=0)
    shares = models.IntegerField(default=0)
    impressions = models.PositiveBigIntegerField(default=0)
    impressions_ctr = models.FloatField(default=0.0)
    
    # Rich dimension aggregates
    traffic_sources = models.JSONField(default=dict, help_text="Search, Suggested, External, Direct breakdown")
    geography = models.JSONField(default=dict, help_text="Top country views breakdown")
    device_types = models.JSONField(default=dict, help_text="Mobile, Desktop, TV, Tablet breakdown")
    top_videos = models.JSONField(default=list, help_text="Top performing video IDs and metrics")
    
    source_api = models.CharField(max_length=64, default='YOUTUBE_ANALYTICS_API')
    is_synthetic = models.BooleanField(
        default=False,
        help_text="Flag indicating offline heuristic fallback when credentials unconfigured"
    )

    class Meta:
        verbose_name = 'Analytics Snapshot'
        verbose_name_plural = 'Analytics Snapshots'
        unique_together = ('channel', 'date_range', 'start_date', 'end_date')
        ordering = ['-end_date']

    def __str__(self):
        return f"Analytics {self.channel.title} ({self.date_range}: {self.start_date} to {self.end_date})"


class AnalyticsMetric(BaseTenantModel):
    """
    Time-series daily metric for granular trend graphing and AI pattern analysis.
    """
    channel = models.ForeignKey(
        YouTubeChannel,
        on_delete=models.CASCADE,
        related_name='daily_metrics'
    )
    metric_date = models.DateField(db_index=True)
    metric_name = models.CharField(max_length=64, db_index=True, help_text="views, watch_time, subs, likes")
    metric_value = models.FloatField(default=0.0)
    source_api = models.CharField(max_length=64, default='YOUTUBE_ANALYTICS_API')

    class Meta:
        verbose_name = 'Analytics Metric'
        verbose_name_plural = 'Analytics Metrics'
        unique_together = ('channel', 'metric_date', 'metric_name')
        ordering = ['-metric_date']

    def __str__(self):
        return f"{self.channel.title} | {self.metric_name} = {self.metric_value} on {self.metric_date}"

