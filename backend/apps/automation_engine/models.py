import uuid
from django.db import models
from apps.core.models import BaseTenantModel
from apps.channels.models import YouTubeChannel

class AutomationWorkflow(BaseTenantModel):
    """
    User-configurable recurring automation workflows.
    Enforces strict idempotency, pause/resume, and human approval limits.
    """
    WORKFLOW_TYPES = [
        ('DAILY_COMMUNITY_REVIEW', 'Daily Community Review'),
        ('WEEKLY_CHANNEL_INTELLIGENCE', 'Weekly Channel Intelligence'),
        ('CONTENT_OPPORTUNITY_DISCOVERY', 'Content Opportunity Discovery'),
        ('PERFORMANCE_IMPROVEMENT', 'Performance Improvement Analysis'),
        ('AUDIENCE_FEEDBACK_INTELLIGENCE', 'Audience Feedback Intelligence'),
        ('RECOMMENDATION_EVALUATION', 'Recommendation Outcome Evaluation'),
        ('MONTHLY_STRATEGY_REVIEW', 'Monthly Strategy Review'),
        ('CONTENT_PRODUCTION_ASSIST', 'Content Production Assistance'),
        ('PUBLISHING_READINESS', 'Publishing Readiness Check'),
    ]

    channel = models.ForeignKey(
        YouTubeChannel,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='automation_workflows',
        help_text="Channel context (null for org-wide workflows)"
    )
    workflow_type = models.CharField(max_length=64, choices=WORKFLOW_TYPES)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, default='')
    is_enabled = models.BooleanField(default=True)
    is_paused = models.BooleanField(default=False)
    schedule_interval_hours = models.PositiveIntegerField(default=24, help_text="Frequency in hours")
    retry_limit = models.PositiveIntegerField(default=3)
    execution_lock = models.BooleanField(default=False, help_text="Concurrency lock preventing overlapping runs")
    last_run_at = models.DateTimeField(null=True, blank=True)
    next_run_at = models.DateTimeField(null=True, blank=True)
    config = models.JSONField(default=dict, blank=True, help_text="Workflow-specific parameters")

    class Meta:
        verbose_name = 'Automation Workflow'
        verbose_name_plural = 'Automation Workflows'
        ordering = ['-created_at']

    def __str__(self):
        status = "PAUSED" if self.is_paused else ("ENABLED" if self.is_enabled else "DISABLED")
        return f"{self.name} [{status}] ({self.workflow_type})"


class AutomationExecution(BaseTenantModel):
    """
    Execution run audit log with timestamps, step traces, and human attention triggers.
    """
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('RUNNING', 'Running'),
        ('SUCCESS', 'Success'),
        ('FAILED', 'Failed'),
        ('CANCELLED', 'Cancelled'),
    ]

    workflow = models.ForeignKey(AutomationWorkflow, on_delete=models.CASCADE, related_name='executions')
    execution_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    status = models.CharField(max_length=32, choices=STATUS_CHOICES, default='PENDING')
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    step_logs = models.JSONField(default=list, blank=True)
    error_message = models.TextField(blank=True, default='')
    items_processed = models.PositiveIntegerField(default=0)
    requires_human_attention = models.BooleanField(default=False)
    human_attention_reason = models.TextField(blank=True, default='')

    class Meta:
        verbose_name = 'Automation Execution'
        verbose_name_plural = 'Automation Executions'
        ordering = ['-started_at']

    def log_step(self, step_name: str, status: str = "COMPLETED", details: dict = None):
        if not self.step_logs:
            self.step_logs = []
        from django.utils import timezone
        self.step_logs.append({
            'step': step_name,
            'status': status,
            'details': details or {},
            'timestamp': timezone.now().isoformat()
        })

    def __str__(self):
        return f"Execution {self.execution_id} ({self.status}) for {self.workflow.name}"

