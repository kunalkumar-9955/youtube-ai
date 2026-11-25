import uuid
from django.db import models
from django.utils import timezone
from apps.core.models import BaseTenantModel
from apps.channels.models import YouTubeChannel, VideoDraft

class ChannelIntelligenceReport(BaseTenantModel):
    """
    Comprehensive multi-metric diagnostic intelligence report for an authorized channel.
    Tracks patterns, retention curves, top/low performers, and explicit data provenance.
    """
    CONFIDENCE_LEVELS = [
        ('HIGH', 'High (Large sample, verified API metrics)'),
        ('MEDIUM', 'Medium (Moderate sample size)'),
        ('LOW', 'Low (Sparse data or early-stage channel)'),
        ('INSUFFICIENT_DATA', 'Insufficient Data (Metrics incomplete)'),
    ]

    DATA_ORIGINS = [
        ('LIVE_YOUTUBE_API', 'Live YouTube Data & Analytics API'),
        ('SYNTHETIC_HEURISTIC_SIMULATION', 'Offline Synthetic Heuristic Simulation'),
    ]

    channel = models.ForeignKey(YouTubeChannel, on_delete=models.CASCADE, related_name='intelligence_reports')
    reporting_period_days = models.PositiveIntegerField(default=28)
    start_date = models.DateField(db_index=True)
    end_date = models.DateField(db_index=True)

    data_origin = models.CharField(max_length=64, choices=DATA_ORIGINS, default='LIVE_YOUTUBE_API')
    data_completeness_score = models.FloatField(default=1.0, help_text="Ratio of available vs expected metric dimensions (0.0 - 1.0)")
    sample_size_videos = models.PositiveIntegerField(default=0)
    sample_size_comments = models.PositiveIntegerField(default=0)
    confidence_level = models.CharField(max_length=32, choices=CONFIDENCE_LEVELS, default='MEDIUM')

    # Deep Analytics Insights
    top_performing_videos = models.JSONField(default=list, blank=True)
    low_performing_videos = models.JSONField(default=list, blank=True)
    content_patterns = models.JSONField(default=dict, blank=True, help_text="Topics attracting vs losing viewers, category trends")
    retention_diagnostics = models.JSONField(default=dict, blank=True, help_text="Watch time drop-off analysis and average view percentages")
    shorts_vs_longform = models.JSONField(default=dict, blank=True, help_text="Format comparison: views, retention, and engagement")
    publishing_frequency = models.FloatField(default=0.0, help_text="Average uploads per week")
    summary_findings = models.JSONField(default=list, blank=True, help_text="Core findings backed by metric evidence")
    limitations = models.TextField(blank=True, default='', help_text="Honest disclosure of data bounds and caveats")

    class Meta:
        verbose_name = 'Channel Intelligence Report'
        verbose_name_plural = 'Channel Intelligence Reports'
        ordering = ['-end_date', '-created_at']

    def __str__(self):
        return f"[{self.channel.title}] Intelligence Report ({self.reporting_period_days}D: {self.start_date} to {self.end_date})"


class ContentPerformanceAnalysis(BaseTenantModel):
    """
    Individual video performance diagnostic record evaluating retention, engagement, and topic fit.
    """
    FORMAT_CHOICES = [
        ('LONG_FORM', 'Standard Long-form Video'),
        ('SHORTS', 'YouTube Shorts (< 60s)'),
        ('LIVE_STREAM', 'Live Stream VOD'),
    ]

    channel = models.ForeignKey(YouTubeChannel, on_delete=models.CASCADE, related_name='content_analyses')
    video_draft = models.ForeignKey(VideoDraft, on_delete=models.SET_NULL, null=True, blank=True, related_name='performance_analyses')
    youtube_video_id = models.CharField(max_length=64, db_index=True, blank=True, default='')
    title = models.CharField(max_length=255)
    video_format = models.CharField(max_length=32, choices=FORMAT_CHOICES, default='LONG_FORM')
    category = models.CharField(max_length=64, blank=True, default='')
    published_at = models.DateTimeField(null=True, blank=True)

    # Core measured metrics
    views = models.PositiveBigIntegerField(default=0)
    watch_time_minutes = models.FloatField(default=0.0)
    avg_view_duration_seconds = models.FloatField(default=0.0)
    avg_view_percentage = models.FloatField(default=0.0)
    ctr_percent = models.FloatField(default=0.0)
    likes = models.IntegerField(default=0)
    comments = models.IntegerField(default=0)
    shares = models.IntegerField(default=0)

    retention_curve_summary = models.JSONField(default=dict, blank=True)
    insights = models.JSONField(
        default=list,
        blank=True,
        help_text="List of structured insights: {finding, supporting_evidence, data_period, confidence, limitations, recommended_action}"
    )
    data_origin = models.CharField(max_length=64, default='LIVE_YOUTUBE_API')
    confidence_level = models.CharField(max_length=32, default='MEDIUM')

    class Meta:
        verbose_name = 'Content Performance Analysis'
        verbose_name_plural = 'Content Performance Analyses'
        ordering = ['-published_at', '-created_at']

    def __str__(self):
        return f"Analysis: {self.title[:40]} ({self.channel.title})"


class TopicOpportunity(BaseTenantModel):
    """
    High-potential content topics identified by combining channel history, audience demand signals,
    and market gaps with documented opportunity scoring.
    """
    SEARCH_INTENTS = [
        ('INFORMATIONAL', 'Informational / How-to'),
        ('TUTORIAL', 'In-depth Tutorial / Walkthrough'),
        ('OPINION', 'Opinion / Thought Leadership'),
        ('COMPARISON', 'Product / Tool Comparison'),
        ('ENTERTAINMENT', 'Entertainment / Storytelling'),
    ]

    FORMATS = [
        ('LONG_FORM', 'Long-form Video'),
        ('SHORTS', 'Short-form Video'),
        ('SERIES', 'Multi-part Content Series'),
    ]

    STATUS_CHOICES = [
        ('DISCOVERED', 'Discovered Opportunity'),
        ('CONVERTED_TO_DRAFT', 'Converted to Video Draft'),
        ('DISMISSED', 'Dismissed by Operator'),
    ]

    channel = models.ForeignKey(YouTubeChannel, on_delete=models.CASCADE, related_name='topic_opportunities')
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default='')
    target_audience = models.CharField(max_length=255, blank=True, default='')
    search_intent = models.CharField(max_length=32, choices=SEARCH_INTENTS, default='INFORMATIONAL')
    content_format = models.CharField(max_length=32, choices=FORMATS, default='LONG_FORM')

    audience_demand_evidence = models.JSONField(default=list, blank=True, help_text="Audience questions and community comments evidencing demand")
    competition_evidence = models.JSONField(default=dict, blank=True, help_text="Market gap and saturation indicators")
    channel_relevance_score = models.FloatField(default=0.8, help_text="Alignment with channel core niche (0.0 - 1.0)")
    estimated_production_effort = models.CharField(max_length=16, default='MEDIUM', choices=[('LOW', 'Low'), ('MEDIUM', 'Medium'), ('HIGH', 'High')])
    
    # Internal documented opportunity score (0 - 100)
    opportunity_score = models.FloatField(default=75.0, help_text="Documented heuristic opportunity rating (NOT YouTube algorithm score)")
    confidence_level = models.CharField(max_length=32, default='MEDIUM')
    
    status = models.CharField(max_length=32, choices=STATUS_CHOICES, default='DISCOVERED', db_index=True)
    converted_draft = models.ForeignKey(VideoDraft, on_delete=models.SET_NULL, null=True, blank=True, related_name='originating_opportunity')

    class Meta:
        verbose_name = 'Topic Opportunity'
        verbose_name_plural = 'Topic Opportunities'
        ordering = ['-opportunity_score', '-created_at']

    def __str__(self):
        return f"[{self.opportunity_score} pts] {self.title} ({self.channel.title})"


class StrategyRecommendation(BaseTenantModel):
    """
    Actionable channel-level strategic guidance proposing content direction, series, and experiments.
    """
    RECOMMENDATION_TYPES = [
        ('SERIES_CREATION', 'Create Multi-part Content Series'),
        ('FORMAT_TEST', 'Test Alternative Video Format (Shorts / Long-form)'),
        ('CATEGORY_EXPANSION', 'Explore Adjacent High-Interest Category'),
        ('RETENTION_FIX', 'Optimize Early-Video Hook & Pacing'),
        ('PUBLISHING_SHIFT', 'Adjust Publishing Window or Frequency'),
    ]

    STATUS_CHOICES = [
        ('PROPOSED', 'Proposed for Human Review'),
        ('ACCEPTED', 'Accepted by Creator'),
        ('REJECTED', 'Rejected / Skipped'),
        ('IN_PROGRESS', 'Currently in Production'),
        ('EVALUATED', 'Evaluated with Real Metrics'),
    ]

    channel = models.ForeignKey(YouTubeChannel, on_delete=models.CASCADE, related_name='strategy_recommendations')
    title = models.CharField(max_length=255)
    recommendation_type = models.CharField(max_length=64, choices=RECOMMENDATION_TYPES, default='SERIES_CREATION')
    current_situation = models.TextField(help_text="Data-backed diagnosis of the channel current baseline")
    key_findings = models.JSONField(default=list, blank=True)
    opportunities = models.JSONField(default=list, blank=True)
    risks = models.JSONField(default=list, blank=True)
    recommended_direction = models.TextField()
    proposed_experiments = models.JSONField(default=list, blank=True)
    expected_outcomes = models.JSONField(default=dict, blank=True)
    evaluation_period_days = models.PositiveIntegerField(default=30)
    status = models.CharField(max_length=32, choices=STATUS_CHOICES, default='PROPOSED', db_index=True)

    class Meta:
        verbose_name = 'Strategy Recommendation'
        verbose_name_plural = 'Strategy Recommendations'
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.status}] {self.title} ({self.channel.title})"


class OptimizationExperiment(BaseTenantModel):
    """
    Controlled A/B or multi-variant experiment evaluating title options, thumbnails, or schedules.
    """
    EXPERIMENT_TYPES = [
        ('TITLE_VARIANT', 'Alternative Title A/B Test'),
        ('THUMBNAIL_VARIANT', 'Alternative Thumbnail Comparison'),
        ('CONTENT_FORMAT', 'Content Format Test (Shorts vs Long)'),
        ('PUBLISHING_SCHEDULE', 'Publishing Time Window Test'),
    ]

    STATUS_CHOICES = [
        ('DRAFT', 'Drafting Experiment'),
        ('RUNNING', 'Experiment in Progress'),
        ('CONCLUDED', 'Concluded with Results'),
        ('CANCELLED', 'Cancelled by Operator'),
    ]

    channel = models.ForeignKey(YouTubeChannel, on_delete=models.CASCADE, related_name='optimization_experiments')
    video_draft = models.ForeignKey(VideoDraft, on_delete=models.SET_NULL, null=True, blank=True, related_name='experiments')
    experiment_type = models.CharField(max_length=64, choices=EXPERIMENT_TYPES, default='TITLE_VARIANT')
    hypothesis = models.TextField(help_text="Formal hypothesis: If we do X, then metric Y will change because Z.")
    success_metric = models.CharField(max_length=64, default='CTR', choices=[('CTR', 'Click-through Rate'), ('VIEWS', 'Views'), ('RETENTION', 'Watch Time / Retention')])
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    measurement_period_days = models.PositiveIntegerField(default=14)
    status = models.CharField(max_length=32, choices=STATUS_CHOICES, default='DRAFT', db_index=True)
    conclusion = models.TextField(blank=True, default='')
    winning_variant = models.CharField(max_length=128, blank=True, default='')

    class Meta:
        verbose_name = 'Optimization Experiment'
        verbose_name_plural = 'Optimization Experiments'
        ordering = ['-created_at']

    def __str__(self):
        return f"Experiment [{self.status}]: {self.hypothesis[:40]} ({self.channel.title})"


class ExperimentVariant(BaseTenantModel):
    """
    Specific candidate variant within an optimization experiment.
    """
    experiment = models.ForeignKey(OptimizationExperiment, on_delete=models.CASCADE, related_name='variants')
    variant_label = models.CharField(max_length=64, help_text="Control A, Candidate B, etc.")
    title_text = models.CharField(max_length=255, blank=True, default='')
    thumbnail_url_or_path = models.CharField(max_length=500, blank=True, default='')
    format_or_schedule_details = models.JSONField(default=dict, blank=True)
    is_control = models.BooleanField(default=False)

    # Measured outcomes
    measured_impressions = models.PositiveBigIntegerField(default=0)
    measured_clicks = models.PositiveBigIntegerField(default=0)
    measured_views = models.PositiveBigIntegerField(default=0)
    measured_ctr = models.FloatField(default=0.0)
    measured_watch_time = models.FloatField(default=0.0)

    class Meta:
        verbose_name = 'Experiment Variant'
        verbose_name_plural = 'Experiment Variants'

    def __str__(self):
        return f"{self.variant_label} for Experiment {self.experiment.id}"


class RecommendationOutcome(BaseTenantModel):
    """
    Closed-loop recommendation memory tracking whether previous AI suggestions were accepted,
    implemented in production, and whether they measurably improved channel performance.
    """
    DECISION_CHOICES = [
        ('ACCEPTED', 'Accepted by Creator'),
        ('REJECTED', 'Rejected by Creator'),
        ('MODIFIED', 'Modified by Creator'),
        ('DEFERRED', 'Deferred for Later'),
    ]

    IMPLEMENTATION_CHOICES = [
        ('IMPLEMENTED', 'Implemented in Published Content'),
        ('PENDING', 'Pending Implementation'),
        ('DISCARDED', 'Discarded / Never Used'),
    ]

    OUTCOME_CHOICES = [
        ('IMPROVED', 'Measurable Performance Improvement (>10%)'),
        ('NO_SIGNIFICANT_CHANGE', 'No Significant Change (-10% to +10%)'),
        ('DECLINED', 'Performance Declined (>10%)'),
        ('INCONCLUSIVE', 'Inconclusive / Insufficient Post-Publish Data'),
        ('NOT_IMPLEMENTED', 'Not Implemented (Skipped from Learning)'),
    ]

    recommendation_id = models.CharField(max_length=128, unique=True, db_index=True)
    channel = models.ForeignKey(YouTubeChannel, on_delete=models.CASCADE, related_name='recommendation_outcomes')
    recommendation_type = models.CharField(max_length=64, db_index=True)
    original_recommendation = models.JSONField(help_text="Exact original payload recommended by AI")
    supporting_evidence = models.JSONField(default=list, blank=True)
    confidence = models.FloatField(default=0.8)

    user_decision = models.CharField(max_length=32, choices=DECISION_CHOICES, default='ACCEPTED')
    implementation_status = models.CharField(max_length=32, choices=IMPLEMENTATION_CHOICES, default='PENDING')
    implemented_draft = models.ForeignKey(VideoDraft, on_delete=models.SET_NULL, null=True, blank=True, related_name='tracked_recommendation')

    evaluation_window_days = models.PositiveIntegerField(default=28)
    baseline_metrics = models.JSONField(default=dict, blank=True, help_text="Pre-implementation channel/video baseline")
    post_implementation_metrics = models.JSONField(default=dict, blank=True, help_text="Observed performance after evaluation window")
    outcome = models.CharField(max_length=32, choices=OUTCOME_CHOICES, default='NOT_IMPLEMENTED', db_index=True)
    notes = models.TextField(blank=True, default='')

    class Meta:
        verbose_name = 'Recommendation Outcome'
        verbose_name_plural = 'Recommendation Outcomes'
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.outcome}] {self.recommendation_type} ({self.recommendation_id[:12]})"


class LearningAdjustment(BaseTenantModel):
    """
    Adaptive scoring weights updated through closed-loop verified outcomes.
    Maintains full auditability, rollback capability, and manual reset controls.
    """
    channel = models.ForeignKey(YouTubeChannel, on_delete=models.CASCADE, null=True, blank=True, related_name='learning_adjustments')
    feature_name = models.CharField(max_length=64, db_index=True, help_text="e.g. demand_signal_weight, ctr_weight, shorts_affinity")
    default_weight = models.FloatField(default=1.0)
    current_weight = models.FloatField(default=1.0)
    sample_count = models.PositiveIntegerField(default=0)
    adjustment_rationale = models.TextField(blank=True, default='')
    is_adaptive_enabled = models.BooleanField(default=True)
    last_adjusted_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Learning Weight Adjustment'
        verbose_name_plural = 'Learning Weight Adjustments'
        unique_together = [('organization', 'channel', 'feature_name')]

    def __str__(self):
        return f"{self.feature_name}: {self.current_weight:.2f} (default: {self.default_weight:.2f}, n={self.sample_count})"
