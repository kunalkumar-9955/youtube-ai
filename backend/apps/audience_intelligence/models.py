from django.db import models
from apps.core.models import BaseTenantModel
from apps.channels.models import YouTubeChannel
from apps.research.models import ResearchTopic

class AudienceInsight(BaseTenantModel):
    """
    Audience sentiment, common interests, and concern snapshots derived from analyzed comments.
    """
    channel = models.ForeignKey(YouTubeChannel, on_delete=models.CASCADE, related_name='audience_insights')
    sample_size = models.PositiveIntegerField(help_text="Number of actual comments analyzed")
    timeframe_days = models.PositiveIntegerField(default=28, help_text="Analyzed window in days (7, 28, 90)")
    positive_percentage = models.FloatField(default=0.0)
    negative_percentage = models.FloatField(default=0.0)
    neutral_percentage = models.FloatField(default=0.0)
    common_concerns = models.JSONField(default=list, blank=True)
    popular_requests = models.JSONField(default=list, blank=True)
    audience_interests = models.JSONField(default=list, blank=True)
    calculated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Audience Insight Snapshot'
        verbose_name_plural = 'Audience Insight Snapshots'
        ordering = ['-calculated_at']

    def __str__(self):
        return f"[{self.channel.title}] Insight ({self.timeframe_days}D, sample={self.sample_size})"


class AudienceQuestion(BaseTenantModel):
    """
    Frequently asked questions extracted from audience comments with clustering & response status.
    """
    STATUS_CHOICES = [
        ('UNANSWERED', 'Unanswered'),
        ('ADDRESSED', 'Addressed in Comments'),
        ('TOPIC_CONVERTED', 'Converted to Video Topic'),
    ]

    channel = models.ForeignKey(YouTubeChannel, on_delete=models.CASCADE, related_name='audience_questions')
    question_text = models.TextField()
    frequency = models.PositiveIntegerField(default=1)
    related_video_title = models.CharField(max_length=255, blank=True, default='')
    suggested_answer = models.TextField(blank=True, default='')
    confidence = models.FloatField(default=0.0)
    supporting_comment_ids = models.JSONField(default=list, blank=True)
    status = models.CharField(max_length=32, choices=STATUS_CHOICES, default='UNANSWERED')

    class Meta:
        verbose_name = 'Audience Question'
        verbose_name_plural = 'Audience Questions'
        ordering = ['-frequency', '-created_at']

    def __str__(self):
        return f"Q (x{self.frequency}): {self.question_text[:50]}"


class ContentDemandSignal(BaseTenantModel):
    """
    Signals of audience interest and video requests mapped into the content discovery pipeline.
    """
    FORMAT_CHOICES = [
        ('LONG_FORM', 'Long-Form Video'),
        ('SHORTS', 'YouTube Shorts'),
        ('SERIES', 'Multi-Part Series'),
    ]

    channel = models.ForeignKey(YouTubeChannel, on_delete=models.CASCADE, related_name='demand_signals')
    requested_topic = models.CharField(max_length=255)
    mention_count = models.PositiveIntegerField(default=1)
    demand_score = models.FloatField(default=50.0, help_text="Calculated demand score 1-100")
    suggested_format = models.CharField(max_length=32, choices=FORMAT_CHOICES, default='LONG_FORM')
    problem_statement = models.TextField(blank=True, default='')
    converted_to_topic = models.ForeignKey(
        ResearchTopic,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='demand_sources'
    )

    class Meta:
        verbose_name = 'Content Demand Signal'
        verbose_name_plural = 'Content Demand Signals'
        ordering = ['-demand_score', '-mention_count']

    def __str__(self):
        return f"Demand [{self.suggested_format}]: {self.requested_topic} (score={self.demand_score})"

