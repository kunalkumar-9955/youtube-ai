from django.db import models
from apps.core.models import BaseTenantModel
from apps.channels.models import VideoDraft, YouTubeChannel

class SEOAnalysis(BaseTenantModel):
    """
    Stores structured SEO metadata suggestions, title variations,
    descriptions, tags, hashtags, and transparent SEO scoring.
    """
    LANGUAGE_CHOICES = [
        ('en', 'English'),
        ('hi', 'Hindi'),
        ('hinglish', 'Hinglish'),
    ]
    FORMAT_CHOICES = [
        ('LONG_FORM', 'Long-Form (16:9)'),
        ('SHORTS', 'YouTube Shorts (9:16)'),
    ]

    draft = models.ForeignKey(
        VideoDraft,
        on_delete=models.CASCADE,
        related_name='seo_analyses',
        null=True,
        blank=True
    )
    topic_title = models.CharField(max_length=255)
    target_keywords = models.JSONField(default=list, help_text="Target focus keywords for search intent")
    language = models.CharField(max_length=16, choices=LANGUAGE_CHOICES, default='en')
    video_format = models.CharField(max_length=16, choices=FORMAT_CHOICES, default='LONG_FORM')
    
    # Generated Titles list: [{"title": "...", "char_count": 52, "main_keyword": "...", "intent": "HOW_TO", "rationale": "...", "warnings": []}]
    title_suggestions = models.JSONField(default=list)
    generated_description = models.TextField(blank=True, default='')
    tags = models.JSONField(default=list)
    hashtags = models.JSONField(default=list)
    
    # SEO Quality Scoring (0 - 100)
    seo_score = models.PositiveIntegerField(default=0, help_text="Internal SEO quality rating (0-100)")
    score_breakdown = models.JSONField(default=dict, help_text="Breakdown of title, description, tags, intent alignment")
    is_ai_generated = models.BooleanField(default=True)

    class Meta:
        verbose_name = 'SEO Analysis'
        verbose_name_plural = 'SEO Analyses'
        ordering = ['-created_at']

    def __str__(self):
        return f"SEO for '{self.topic_title}' ({self.language}) - Score: {self.seo_score}/100"


class CompetitorAnalysis(BaseTenantModel):
    """
    Stores publicly permitted YouTube metadata for competitor videos and channels.
    Clearly marks data origin and prevents any claim to private competitor analytics.
    """
    channel = models.ForeignKey(
        YouTubeChannel,
        on_delete=models.CASCADE,
        related_name='competitor_benchmarks',
        null=True,
        blank=True
    )
    competitor_channel_id = models.CharField(max_length=128, db_index=True)
    competitor_channel_name = models.CharField(max_length=255, blank=True)
    video_url = models.CharField(max_length=512)
    video_id = models.CharField(max_length=64, db_index=True)
    video_title = models.CharField(max_length=512)
    video_description = models.TextField(blank=True, default='')
    view_count = models.PositiveBigIntegerField(default=0)
    category = models.CharField(max_length=64, blank=True, default='')
    published_at = models.DateTimeField(null=True, blank=True)
    
    # Analysis & insights extracted from public metadata
    insights = models.JSONField(default=dict, help_text="Public keyword patterns, title hooks, tag analysis")
    data_origin = models.CharField(max_length=64, default='PUBLIC_YOUTUBE_METADATA')

    class Meta:
        verbose_name = 'Competitor Analysis'
        verbose_name_plural = 'Competitor Analyses'
        ordering = ['-created_at']

    def __str__(self):
        return f"Competitor: {self.video_title[:40]} ({self.competitor_channel_name})"

