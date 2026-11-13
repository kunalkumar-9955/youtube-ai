import hashlib
from django.db import models
from django.conf import settings
from django.utils import timezone
from django.core.exceptions import ValidationError, PermissionDenied
from apps.core.models import BaseTenantModel

class YouTubeChannel(BaseTenantModel):
    """
    Represents an isolated YouTube Channel under an Organization tenant.
    """
    SYNC_STATUS_CHOICES = [
        ('CONNECTED', 'Connected & Healthy'),
        ('PENDING_AUTH', 'Pending Authorization'),
        ('DISCONNECTED', 'Disconnected'),
        ('ERROR', 'Sync Error'),
    ]

    channel_id = models.CharField(max_length=128, db_index=True, help_text="YouTube UC... identifier")
    title = models.CharField(max_length=255)
    handle = models.CharField(max_length=128, blank=True, null=True, help_text="@channel_handle")
    description = models.TextField(blank=True, default='')
    custom_url = models.URLField(blank=True, null=True)
    thumbnail_url = models.URLField(blank=True, null=True)
    subscriber_count = models.PositiveBigIntegerField(default=0)
    video_count = models.PositiveIntegerField(default=0)
    view_count = models.PositiveBigIntegerField(default=0)
    
    is_active = models.BooleanField(default=True)
    sync_status = models.CharField(max_length=32, choices=SYNC_STATUS_CHOICES, default='CONNECTED')
    
    # Critical Safety Feature:
    human_approval_required = models.BooleanField(
        default=True,
        help_text="Enforces that all scripts, assets, and uploads for this channel require manual human approval."
    )

    class Meta:
        verbose_name = 'YouTube Channel'
        verbose_name_plural = 'YouTube Channels'
        unique_together = ('organization', 'channel_id')
        ordering = ['-created_at']

    def clean(self):
        super().clean()
        if getattr(settings, 'ENFORCE_HUMAN_APPROVAL', True) and not self.human_approval_required:
            raise ValidationError({'human_approval_required': 'System policy strictly forbids disabling human approval.'})

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.title} ({self.handle or self.channel_id})"


class ChannelCredential(BaseTenantModel):
    """
    Stores encrypted/secure token metadata for YouTube Data API v3.
    """
    channel = models.OneToOneField(YouTubeChannel, on_delete=models.CASCADE, related_name='credentials')
    token_uri = models.CharField(max_length=255, default='https://oauth2.googleapis.com/token')
    scopes = models.JSONField(default=list)
    is_valid = models.BooleanField(default=True)
    last_refreshed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = 'Channel Credential'
        verbose_name_plural = 'Channel Credentials'

    def __str__(self):
        return f"Credentials for {self.channel.title}"


class VideoDraft(BaseTenantModel):
    """
    Represents video concepts, scripts, and production cuts subject to
    strict human-in-the-loop review before publication.
    """
    STATUS_CHOICES = [
        ('DRAFT', 'Draft / In Progress'),
        ('PENDING_APPROVAL', 'Pending Human Review'),
        ('APPROVED', 'Approved by Human Reviewer'),
        ('REJECTED', 'Rejected'),
        ('PUBLISHED', 'Published to YouTube'),
    ]

    channel = models.ForeignKey(YouTubeChannel, on_delete=models.CASCADE, related_name='videos')
    title = models.CharField(max_length=255)
    script = models.TextField(blank=True, default='')
    description = models.TextField(blank=True, default='')
    tags = models.JSONField(default=list, blank=True)
    status = models.CharField(max_length=32, choices=STATUS_CHOICES, default='DRAFT')

    # Security & Integrity: Hash of (title + script + description + tags)
    content_hash = models.CharField(max_length=64, blank=True, null=True, help_text="Cryptographic SHA256 of approved content")
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='approved_videos'
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True, default='')

    class Meta:
        verbose_name = 'Video Draft'
        verbose_name_plural = 'Video Drafts'
        ordering = ['-created_at']

    def compute_hash(self) -> str:
        tag_str = ','.join(sorted(self.tags)) if isinstance(self.tags, list) else str(self.tags)
        payload = f"{self.title}|{self.script}|{self.description}|{tag_str}"
        return hashlib.sha256(payload.encode('utf-8')).hexdigest()

    def clean(self):
        super().clean()
        # If approved, verify that content matches the signed hash
        if self.status == 'APPROVED' and self.content_hash:
            current_hash = self.compute_hash()
            if current_hash != self.content_hash:
                # Content has been modified after approval! Invalidate approval immediately!
                self.status = 'DRAFT'
                self.approved_by = None
                self.approved_at = None
                self.content_hash = None

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    def approve(self, user):
        """
        Grants human approval. Only authorized members of the channel's organization can approve.
        """
        if not user or not user.is_authenticated:
            raise PermissionDenied("Authentication required for human approval.")

        # Check membership
        membership = user.memberships.filter(organization=self.organization).first()
        if not user.is_superuser and (not membership or not (membership.can_approve_videos or membership.role in ['OWNER', 'ADMIN', 'REVIEWER'])):
            raise PermissionDenied("User does not have sign-off permission in this workspace.")

        self.status = 'APPROVED'
        self.approved_by = user
        self.approved_at = timezone.now()
        self.content_hash = self.compute_hash()
        self.rejection_reason = ''
        self.save()

    def reject(self, user, reason=""):
        if not user or not user.is_authenticated:
            raise PermissionDenied("Authentication required.")
        membership = user.memberships.filter(organization=self.organization).first()
        if not user.is_superuser and (not membership or not (membership.can_approve_videos or membership.role in ['OWNER', 'ADMIN', 'REVIEWER'])):
            raise PermissionDenied("User does not have review permission.")

        self.status = 'REJECTED'
        self.approved_by = None
        self.approved_at = None
        self.content_hash = None
        self.rejection_reason = reason
        self.save()

    def verify_publish_readiness(self):
        """
        Absolute gatekeeper before any upload or publish action.
        """
        if getattr(settings, 'ENFORCE_HUMAN_APPROVAL', True) or self.channel.human_approval_required:
            if self.status != 'APPROVED':
                raise ValidationError(f"Publishing blocked: Video status is '{self.status}', but must be 'APPROVED'.")
            if not self.approved_by:
                raise ValidationError("Publishing blocked: No human approver recorded.")
            if self.compute_hash() != self.content_hash:
                raise ValidationError("Publishing blocked: Content was altered after human sign-off.")
        return True

    def __str__(self):
        return f"{self.title} [{self.status}] ({self.channel.title})"
