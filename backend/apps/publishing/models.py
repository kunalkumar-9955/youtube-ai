from django.db import models
from django.conf import settings
from django.utils import timezone
from apps.core.models import BaseTenantModel
from apps.channels.models import VideoDraft, YouTubeChannel

class PublishingSchedule(BaseTenantModel):
    """
    Manages planned publication slots for approved video drafts.
    Timestamps are stored in UTC; displayed in the user's configured timezone.
    """
    STATUS_CHOICES = [
        ('SCHEDULED', 'Scheduled for Upload'),
        ('IN_PROGRESS', 'Publishing In Progress'),
        ('CANCELLED', 'Cancelled by User or System'),
        ('COMPLETED', 'Successfully Published'),
        ('FAILED', 'Upload / Publishing Failed'),
    ]
    VISIBILITY_CHOICES = [
        ('PRIVATE', 'Private (Default)'),
        ('UNLISTED', 'Unlisted'),
        ('PUBLIC', 'Public (Requires Explicit Human Sign-off)'),
    ]

    draft = models.OneToOneField(
        VideoDraft,
        on_delete=models.CASCADE,
        related_name='publishing_schedule'
    )
    channel = models.ForeignKey(
        YouTubeChannel,
        on_delete=models.CASCADE,
        related_name='scheduled_publications'
    )
    scheduled_time_utc = models.DateTimeField(db_index=True)
    user_timezone = models.CharField(max_length=64, default='UTC')
    visibility = models.CharField(
        max_length=16,
        choices=VISIBILITY_CHOICES,
        default='PRIVATE'
    )
    status = models.CharField(
        max_length=32,
        choices=STATUS_CHOICES,
        default='SCHEDULED'
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='created_schedules'
    )
    cancellation_reason = models.TextField(blank=True, default='')

    class Meta:
        verbose_name = 'Publishing Schedule'
        verbose_name_plural = 'Publishing Schedules'
        ordering = ['scheduled_time_utc']

    def cancel(self, reason: str = "Schedule cancelled by user."):
        self.status = 'CANCELLED'
        self.cancellation_reason = reason
        self.save()

    def __str__(self):
        return f"Schedule for '{self.draft.title}' at {self.scheduled_time_utc} UTC [{self.status}]"


class PublishingApproval(BaseTenantModel):
    """
    Cryptographic immutable audit record for human sign-off events.
    Verifies that no public upload occurs without affirmative human authorization.
    """
    STATE_CHOICES = [
        ('DRAFT', 'Draft'),
        ('SEO_READY', 'SEO Metadata Generated'),
        ('READY_FOR_REVIEW', 'Ready for Final Review'),
        ('PENDING_APPROVAL', 'Pending Human Review'),
        ('APPROVED', 'Approved by Human Reviewer'),
        ('SCHEDULED', 'Scheduled for Publishing'),
        ('UPLOADING', 'Uploading to YouTube'),
        ('UPLOADED_PRIVATE', 'Uploaded as Private'),
        ('PUBLISHED', 'Published Live'),
        ('REJECTED', 'Rejected'),
        ('FAILED', 'Publishing Failed'),
        ('CANCELLED', 'Cancelled'),
    ]

    draft = models.ForeignKey(
        VideoDraft,
        on_delete=models.CASCADE,
        related_name='approval_history'
    )
    approver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='publishing_approvals'
    )
    from_state = models.CharField(max_length=32, choices=STATE_CHOICES)
    to_state = models.CharField(max_length=32, choices=STATE_CHOICES)
    
    # Cryptographic integrity bounds
    video_binary_hash = models.CharField(max_length=64, help_text="SHA-256 of rendered MP4 binary")
    metadata_hash = models.CharField(max_length=64, help_text="SHA-256 of title + description + tags")
    script_version = models.PositiveIntegerField(null=True, blank=True)
    
    # Critical Safety Gate:
    is_public_authorized = models.BooleanField(
        default=False,
        help_text="Explicit affirmative flag permitting public publishing. Defaults to False."
    )
    emergency_kill_switch_active = models.BooleanField(
        default=False,
        help_text="When True, halts any active or queued upload immediately."
    )
    notes = models.TextField(blank=True, default='')

    class Meta:
        verbose_name = 'Publishing Approval'
        verbose_name_plural = 'Publishing Approvals'
        ordering = ['-created_at']

    def __str__(self):
        return f"Approval {self.draft.title}: {self.from_state} -> {self.to_state} by {self.approver}"


class UploadSession(BaseTenantModel):
    """
    Tracks stateful resumable upload sessions to the YouTube Data API v3.
    """
    STATUS_CHOICES = [
        ('INITIALIZED', 'Upload Initialized'),
        ('UPLOADING', 'Uploading Chunks'),
        ('COMPLETED', 'Upload Completed'),
        ('FAILED', 'Upload Failed'),
        ('CANCELLED', 'Upload Cancelled'),
    ]
    VISIBILITY_CHOICES = [
        ('PRIVATE', 'Private'),
        ('UNLISTED', 'Unlisted'),
        ('PUBLIC', 'Public'),
    ]

    draft = models.ForeignKey(
        VideoDraft,
        on_delete=models.CASCADE,
        related_name='upload_sessions'
    )
    channel = models.ForeignKey(
        YouTubeChannel,
        on_delete=models.CASCADE,
        related_name='upload_sessions'
    )
    youtube_video_id = models.CharField(max_length=64, blank=True, null=True, db_index=True)
    resumable_upload_url = models.TextField(blank=True, null=True)
    bytes_uploaded = models.PositiveBigIntegerField(default=0)
    total_bytes = models.PositiveBigIntegerField(default=0)
    visibility = models.CharField(max_length=16, choices=VISIBILITY_CHOICES, default='PRIVATE')
    status = models.CharField(max_length=32, choices=STATUS_CHOICES, default='INITIALIZED')
    retries_attempted = models.PositiveIntegerField(default=0)
    error_message = models.TextField(blank=True, default='')
    completed_at = models.DateTimeField(null=True, blank=True)
    thumbnail_uploaded = models.BooleanField(default=False)

    class Meta:
        verbose_name = 'Upload Session'
        verbose_name_plural = 'Upload Sessions'
        ordering = ['-created_at']

    def __str__(self):
        return f"Upload {self.id} for '{self.draft.title}' [{self.status}]"


class PublishingAuditLog(BaseTenantModel):
    """
    Immutable security audit trail for all publishing, approval, and channel lifecycle events.
    """
    EVENT_TYPES = [
        ('APPROVAL_GRANTED', 'Human Approval Granted'),
        ('APPROVAL_REVOKED', 'Approval Revoked / Invalidated'),
        ('PUBLIC_SIGN_OFF', 'Explicit Public Publish Sign-Off'),
        ('UPLOAD_PREPARED', 'Video Upload Prepared & Verified'),
        ('UPLOAD_STARTED', 'YouTube Resumable Upload Started'),
        ('UPLOAD_SUCCESS', 'YouTube Upload Successfully Completed'),
        ('UPLOAD_FAILED', 'YouTube Upload Failed'),
        ('EMERGENCY_KILL_SWITCH', 'Emergency Publishing Kill Switch Activated'),
        ('SCHEDULE_CREATED', 'Publishing Schedule Created'),
        ('SCHEDULE_CANCELLED', 'Publishing Schedule Cancelled'),
    ]

    event_type = models.CharField(max_length=64, choices=EVENT_TYPES, db_index=True)
    draft = models.ForeignKey(
        VideoDraft,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='audit_events'
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='publishing_audit_events'
    )
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    details = models.JSONField(default=dict)

    class Meta:
        verbose_name = 'Publishing Audit Log'
        verbose_name_plural = 'Publishing Audit Logs'
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.event_type}] by {self.user} at {self.created_at}"

