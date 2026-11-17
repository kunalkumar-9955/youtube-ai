from django.db import models
from django.utils import timezone
from apps.core.models import BaseTenantModel
from apps.channels.models import YouTubeChannel
from apps.core.security import encrypt_token, decrypt_token

class YouTubeOAuthConnection(BaseTenantModel):
    """
    Manages OAuth2 token lifecycle for an authorized YouTube Channel.
    Tokens are encrypted at rest using AES-128-CBC with HMAC-SHA256 (Fernet).
    """
    channel = models.OneToOneField(
        YouTubeChannel,
        on_delete=models.CASCADE,
        related_name='oauth_connection'
    )
    google_account_email = models.EmailField(blank=True, default='')
    encrypted_access_token = models.TextField(blank=True, null=True)
    encrypted_refresh_token = models.TextField(blank=True, null=True)
    token_expiry = models.DateTimeField(null=True, blank=True)
    scopes = models.JSONField(
        default=list,
        help_text="Granted Google OAuth scopes (e.g. youtube.readonly, youtube.upload)"
    )
    state_nonce = models.CharField(max_length=128, blank=True, help_text="CSRF state nonce for verification")
    is_connected = models.BooleanField(default=False)
    last_sync_at = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField(blank=True, default='')

    class Meta:
        verbose_name = 'YouTube OAuth Connection'
        verbose_name_plural = 'YouTube OAuth Connections'

    def set_access_token(self, raw_token: str):
        self.encrypted_access_token = encrypt_token(raw_token)

    def get_access_token(self) -> str | None:
        return decrypt_token(self.encrypted_access_token)

    def set_refresh_token(self, raw_token: str):
        self.encrypted_refresh_token = encrypt_token(raw_token)

    def get_refresh_token(self) -> str | None:
        return decrypt_token(self.encrypted_refresh_token)

    @property
    def is_token_expired(self) -> bool:
        if not self.token_expiry:
            return True
        return timezone.now() >= self.token_expiry

    def disconnect(self):
        """Disconnects the OAuth link securely by clearing encrypted tokens."""
        self.encrypted_access_token = None
        self.encrypted_refresh_token = None
        self.token_expiry = None
        self.is_connected = False
        self.error_message = 'Channel manually disconnected by user.'
        self.save()

    def __str__(self):
        status = 'CONNECTED' if self.is_connected else 'DISCONNECTED'
        return f"OAuth [{status}] for {self.channel.title} ({self.channel.channel_id})"


class ChannelSnapshot(BaseTenantModel):
    """
    Periodic historical snapshot of authorized channel performance.
    """
    channel = models.ForeignKey(
        YouTubeChannel,
        on_delete=models.CASCADE,
        related_name='snapshots'
    )
    subscriber_count = models.PositiveBigIntegerField(default=0)
    view_count = models.PositiveBigIntegerField(default=0)
    video_count = models.PositiveIntegerField(default=0)
    snapshot_date = models.DateField(default=timezone.now, db_index=True)
    raw_statistics = models.JSONField(default=dict)

    class Meta:
        verbose_name = 'Channel Snapshot'
        verbose_name_plural = 'Channel Snapshots'
        unique_together = ('channel', 'snapshot_date')
        ordering = ['-snapshot_date']

    def __str__(self):
        return f"{self.channel.title} Snapshot on {self.snapshot_date} (Subs: {self.subscriber_count})"


class ChannelConfig(BaseTenantModel):
    """
    Organization-level configurations and publishing preferences for a YouTube channel.
    """
    VISIBILITY_CHOICES = [
        ('PRIVATE', 'Private (Default & Recommended)'),
        ('UNLISTED', 'Unlisted'),
        ('PUBLIC', 'Public (Requires Explicit Human Sign-off)'),
    ]
    FORMAT_CHOICES = [
        ('LONG_FORM', 'Long-form (16:9)'),
        ('SHORTS', 'Shorts (9:16)'),
    ]

    channel = models.OneToOneField(
        YouTubeChannel,
        on_delete=models.CASCADE,
        related_name='config'
    )
    target_audience = models.CharField(max_length=255, default='General Audience')
    preferred_language = models.CharField(max_length=32, default='en')
    content_categories = models.JSONField(default=list)
    brand_identity = models.TextField(blank=True, default='')
    default_visibility = models.CharField(
        max_length=16,
        choices=VISIBILITY_CHOICES,
        default='PRIVATE',
        help_text="Safety rule: Default must remain PRIVATE."
    )
    default_video_format = models.CharField(
        max_length=16,
        choices=FORMAT_CHOICES,
        default='LONG_FORM'
    )

    class Meta:
        verbose_name = 'Channel Configuration'
        verbose_name_plural = 'Channel Configurations'

    def __str__(self):
        return f"Config for {self.channel.title} (Default: {self.default_visibility})"

