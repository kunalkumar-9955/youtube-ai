from django.db import models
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
