from django.db import models
from django.conf import settings
from apps.core.models import BaseTenantModel
from apps.channels.models import YouTubeChannel

class UserNotification(BaseTenantModel):
    """
    In-app notification system tracking operational alerts, approval requests, and automation events.
    """
    CATEGORY_CHOICES = [
        ('NEW_COMMENT', 'New Comment Received'),
        ('UNANSWERED_QUESTION', 'Unanswered Audience Question'),
        ('REPLY_SUGGESTION_READY', 'Reply Draft Ready For Review'),
        ('APPROVAL_REQUIRED', 'Human Approval Required'),
        ('PUBLISHING_READINESS', 'Publishing Readiness Check'),
        ('UPLOAD_COMPLETED', 'Upload Succeeded'),
        ('UPLOAD_FAILED', 'Upload Failed'),
        ('ANALYTICS_REPORT', 'Weekly Analytics Report'),
        ('AUTOMATION_FAILED', 'Automation Error'),
        ('OAUTH_EXPIRATION', 'OAuth Token Expiration Warning'),
        ('CHANNEL_SYNC_ERROR', 'Channel Sync Warning'),
    ]

    PRIORITY_CHOICES = [
        ('LOW', 'Low'),
        ('NORMAL', 'Normal'),
        ('HIGH', 'High'),
        ('URGENT', 'Urgent'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='notifications',
        help_text="Target user (null for tenant-wide broadcast)"
    )
    channel = models.ForeignKey(
        YouTubeChannel,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='notifications'
    )
    category = models.CharField(max_length=64, choices=CATEGORY_CHOICES)
    priority = models.CharField(max_length=16, choices=PRIORITY_CHOICES, default='NORMAL')
    title = models.CharField(max_length=255)
    message = models.TextField()
    action_url = models.CharField(max_length=500, blank=True, default='')
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = 'User Notification'
        verbose_name_plural = 'User Notifications'
        ordering = ['-created_at']

    def __str__(self):
        status = "READ" if self.is_read else "UNREAD"
        return f"[{self.priority}][{status}] {self.title}"


class NotificationPreference(BaseTenantModel):
    """
    User preference toggles for different notification categories.
    """
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notification_preferences')
    category = models.CharField(max_length=64)
    is_enabled = models.BooleanField(default=True)
    min_priority = models.CharField(max_length=16, default='NORMAL')

    class Meta:
        verbose_name = 'Notification Preference'
        verbose_name_plural = 'Notification Preferences'
        unique_together = [('user', 'category')]

    def __str__(self):
        return f"Pref for {self.user.username}: {self.category} ({'ON' if self.is_enabled else 'OFF'})"

