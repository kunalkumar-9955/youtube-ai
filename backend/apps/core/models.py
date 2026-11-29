import uuid
from django.db import models
from django.conf import settings

class TimeStampedModel(models.Model):
    """Abstract model providing automatic timestamp tracking."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
        ordering = ['-created_at']


class TenantQuerySet(models.QuerySet):
    """
    Enforces tenant-scoped database operations.
    """
    def for_organization(self, organization):
        if not organization:
            return self.none()
        return self.filter(organization=organization)

    def for_user(self, user):
        if not user or not user.is_authenticated:
            if getattr(settings, 'DEBUG', False):
                return self.all()
            return self.none()
        if user.is_superuser:
            return self.all()
        org_ids = user.memberships.values_list('organization_id', flat=True)
        return self.filter(organization_id__in=org_ids)


class TenantManager(models.Manager):
    def get_queryset(self):
        return TenantQuerySet(self.model, using=self._db)

    def for_organization(self, organization):
        return self.get_queryset().for_organization(organization)

    def for_user(self, user):
        return self.get_queryset().for_user(user)


class BaseTenantModel(TimeStampedModel):
    """
    Abstract model establishing tenant isolation across all domain models.
    Every entity belongs to an Organization and is filtered via TenantManager.
    """
    organization = models.ForeignKey(
        'accounts.Organization',
        on_delete=models.CASCADE,
        related_name="%(app_label)s_%(class)s_set",
        db_index=True,
    )

    objects = TenantManager()

    class Meta:
        abstract = True
        ordering = ['-created_at']


class AuditLog(TimeStampedModel):
    """
    Immutable audit log recording critical actions, especially human approvals.
    """
    ACTION_CHOICES = [
        ('CREATE', 'Created'),
        ('UPDATE', 'Updated'),
        ('DELETE', 'Deleted'),
        ('APPROVE', 'Approved Publication'),
        ('REJECT', 'Rejected Draft'),
        ('INVALIDATE', 'Invalidated Due to Content Modification'),
        ('EXECUTE', 'AI Execution'),
    ]

    action = models.CharField(max_length=32, choices=ACTION_CHOICES, db_index=True)
    entity_type = models.CharField(max_length=64, db_index=True)
    entity_id = models.CharField(max_length=128, db_index=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='audit_logs',
    )
    details = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        verbose_name = 'Audit Log'
        verbose_name_plural = 'Audit Logs'
        ordering = ['-created_at']

    def __str__(self):
        actor_name = self.actor.username if self.actor else 'SYSTEM'
        return f"[{self.created_at:%Y-%m-%d %H:%M:%S}] {actor_name} -> {self.action} on {self.entity_type}:{self.entity_id}"


class TaskExecution(TimeStampedModel):
    """
    Centralized task lifecycle tracking across all asynchronous workers and agent pipelines.
    Enforces auditability, timeout detection, retry management, and crash recovery.
    """
    STATUS_CHOICES = [
        ('PENDING', 'Pending Dispatch'),
        ('QUEUED', 'Queued in Broker'),
        ('RUNNING', 'Running / In Progress'),
        ('RETRYING', 'Retrying Transient Failure'),
        ('COMPLETED', 'Successfully Completed'),
        ('FAILED', 'Failed Permanently'),
        ('CANCELLED', 'Cancelled by Operator'),
        ('TIMEOUT', 'Execution Timed Out / Abandoned'),
    ]

    task_id = models.CharField(max_length=128, unique=True, db_index=True)
    organization = models.ForeignKey(
        'accounts.Organization',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='task_executions',
        db_index=True,
    )
    task_type = models.CharField(max_length=64, db_index=True)
    status = models.CharField(max_length=32, choices=STATUS_CHOICES, default='PENDING', db_index=True)
    initiated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='initiated_tasks'
    )
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    retry_count = models.PositiveIntegerField(default=0)
    max_retries = models.PositiveIntegerField(default=3)
    progress_percent = models.PositiveSmallIntegerField(default=0)
    duration_sec = models.FloatField(default=0.0)
    error_summary = models.TextField(blank=True, default='')
    is_stuck = models.BooleanField(default=False, db_index=True)
    is_retryable = models.BooleanField(default=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        verbose_name = 'Task Execution'
        verbose_name_plural = 'Task Executions'
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.status}] {self.task_type} ({self.task_id[:12]})"


class SystemIncident(TimeStampedModel):
    """
    Operational incident tracking for critical platform errors, worker failures,
    security breaches, and AI provider degradations with an acknowledgment workflow.
    """
    SEVERITY_CHOICES = [
        ('CRITICAL', 'Critical - Service Impacting'),
        ('HIGH', 'High - Degradation / Heavy Failure'),
        ('MEDIUM', 'Medium - Recoverable Failure'),
        ('LOW', 'Low - Minor Anomaly'),
        ('INFORMATIONAL', 'Informational Notice'),
    ]

    CATEGORY_CHOICES = [
        ('SECURITY', 'Security & Tenant Isolation'),
        ('AI_PROVIDER', 'AI Provider & Model Degradation'),
        ('WORKER_FAILURE', 'Worker & Task Crash'),
        ('DATABASE', 'PostgreSQL Connectivity / Performance'),
        ('RENDERING', 'FFmpeg / Media Synthesis Error'),
        ('API', 'External API / Rate Limit Exceeded'),
        ('STORAGE', 'Disk / Asset Storage Warning'),
        ('SYSTEM', 'General System / Resource Constraint'),
    ]

    STATUS_CHOICES = [
        ('OPEN', 'Open & Unacknowledged'),
        ('ACKNOWLEDGED', 'Acknowledged by Operator'),
        ('RESOLVED', 'Resolved'),
    ]

    organization = models.ForeignKey(
        'accounts.Organization',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='incidents',
        db_index=True,
    )
    severity = models.CharField(max_length=32, choices=SEVERITY_CHOICES, default='MEDIUM', db_index=True)
    category = models.CharField(max_length=32, choices=CATEGORY_CHOICES, default='SYSTEM', db_index=True)
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default='')
    status = models.CharField(max_length=32, choices=STATUS_CHOICES, default='OPEN', db_index=True)
    component = models.CharField(max_length=64, db_index=True)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='resolved_incidents'
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolution_notes = models.TextField(blank=True, default='')

    class Meta:
        verbose_name = 'System Incident'
        verbose_name_plural = 'System Incidents'
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.severity}] [{self.status}] {self.title} ({self.component})"
