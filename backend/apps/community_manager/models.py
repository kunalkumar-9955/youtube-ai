import hashlib
from django.db import models
from django.conf import settings
from apps.core.models import BaseTenantModel
from apps.channels.models import YouTubeChannel, VideoDraft

class CommunityComment(BaseTenantModel):
    """
    Stores public YouTube comments collected via YouTube Data API v3.
    """
    MODERATION_STATUSES = [
        ('PUBLISHED', 'Published'),
        ('HELD_FOR_REVIEW', 'Held For Review'),
        ('LIKELY_SPAM', 'Likely Spam'),
    ]

    channel = models.ForeignKey(YouTubeChannel, on_delete=models.CASCADE, related_name='community_comments')
    video = models.ForeignKey(VideoDraft, on_delete=models.SET_NULL, null=True, blank=True, related_name='community_comments')
    youtube_video_id = models.CharField(max_length=64, db_index=True)
    comment_id = models.CharField(max_length=128, db_index=True)
    parent_comment_id = models.CharField(max_length=128, blank=True, default='')
    author_name = models.CharField(max_length=255, default='Anonymous')
    author_channel_id = models.CharField(max_length=128, blank=True, default='')
    author_profile_image = models.URLField(max_length=500, blank=True, default='')
    text = models.TextField(help_text="Sanitized public comment text")
    like_count = models.IntegerField(default=0)
    published_at = models.DateTimeField(db_index=True)
    moderation_status = models.CharField(max_length=32, choices=MODERATION_STATUSES, default='PUBLISHED')
    is_spam_detected = models.BooleanField(default=False)

    class Meta:
        verbose_name = 'Community Comment'
        verbose_name_plural = 'Community Comments'
        ordering = ['-published_at']
        unique_together = [('organization', 'channel', 'comment_id')]

    def __str__(self):
        return f"[{self.channel.title}] {self.author_name}: {self.text[:40]}"


class CommentClassification(BaseTenantModel):
    """
    AI evaluation of sentiment, category, spam flags, and recommended action.
    """
    CATEGORIES = [
        ('POSITIVE', 'Positive'),
        ('NEGATIVE', 'Negative'),
        ('NEUTRAL', 'Neutral'),
        ('QUESTION', 'Question'),
        ('SUGGESTION', 'Suggestion'),
        ('APPRECIATION', 'Appreciation'),
        ('COMPLAINT', 'Complaint'),
        ('SPAM', 'Spam'),
        ('POTENTIALLY_HARMFUL', 'Potentially Harmful'),
        ('BUSINESS_INQUIRY', 'Business Inquiry'),
    ]

    ACTIONS = [
        ('REPLY', 'Reply'),
        ('IGNORE', 'Ignore'),
        ('FLAG_SPAM', 'Flag Spam'),
        ('INVESTIGATE', 'Investigate'),
        ('ESCALATE', 'Escalate'),
    ]

    comment = models.OneToOneField(CommunityComment, on_delete=models.CASCADE, related_name='classification')
    category = models.CharField(max_length=32, choices=CATEGORIES, default='NEUTRAL')
    confidence = models.FloatField(default=0.0)
    explanation = models.TextField(blank=True, default='')
    recommended_action = models.CharField(max_length=32, choices=ACTIONS, default='IGNORE')
    is_spam_or_abuse = models.BooleanField(default=False)
    spam_reasons = models.JSONField(default=list, blank=True)
    classified_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Comment Classification'
        verbose_name_plural = 'Comment Classifications'
        ordering = ['-created_at']

    def __str__(self):
        return f"Classification: {self.category} ({self.confidence:.2f}) on {self.comment_id}"


class ReplyDraft(BaseTenantModel):
    """
    AI-generated reply draft requiring explicit human review and approval before posting.
    """
    STATUS_CHOICES = [
        ('PENDING_REVIEW', 'Pending Review'),
        ('APPROVED', 'Approved'),
        ('REJECTED', 'Rejected'),
        ('SCHEDULED', 'Scheduled'),
        ('POSTING', 'Posting'),
        ('POSTED', 'Posted'),
        ('FAILED', 'Failed'),
        ('CANCELLED', 'Cancelled'),
    ]

    TONE_CHOICES = [
        ('FRIENDLY', 'Friendly'),
        ('PROFESSIONAL', 'Professional'),
        ('CONCISE', 'Concise'),
        ('DETAILED', 'Detailed'),
        ('CLARIFICATION_REQUEST', 'Clarification Request'),
    ]

    LANGUAGE_CHOICES = [
        ('ENGLISH', 'English'),
        ('HINDI', 'Hindi'),
        ('HINGLISH', 'Hinglish'),
    ]

    comment = models.ForeignKey(CommunityComment, on_delete=models.CASCADE, related_name='replies')
    reply_text = models.TextField(help_text="Suggested reply text")
    tone = models.CharField(max_length=32, choices=TONE_CHOICES, default='FRIENDLY')
    language = models.CharField(max_length=32, choices=LANGUAGE_CHOICES, default='ENGLISH')
    status = models.CharField(max_length=32, choices=STATUS_CHOICES, default='PENDING_REVIEW')
    
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='approved_replies'
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    scheduled_time_utc = models.DateTimeField(null=True, blank=True)
    posted_at = models.DateTimeField(null=True, blank=True)
    posted_reply_id = models.CharField(max_length=128, blank=True, default='')
    error_message = models.TextField(blank=True, default='')
    content_hash = models.CharField(max_length=64, blank=True, default='')

    class Meta:
        verbose_name = 'Reply Draft'
        verbose_name_plural = 'Reply Drafts'
        ordering = ['-created_at']

    def compute_hash(self) -> str:
        payload = f"{self.comment_id}|{self.reply_text}|{self.tone}|{self.language}"
        return hashlib.sha256(payload.encode('utf-8')).hexdigest()

    def invalidate_approval(self, reason: str = "Reply text modified after approval."):
        self.status = 'PENDING_REVIEW'
        self.approved_by = None
        self.approved_at = None
        self.content_hash = ''
        self.error_message = reason

    def save(self, *args, **kwargs):
        # Auto-invalidate if modified post-approval
        if self.status == 'APPROVED' and self.content_hash:
            if self.compute_hash() != self.content_hash:
                self.invalidate_approval("Reply content tampered post approval.")
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Reply ({self.status}): {self.reply_text[:35]}"


class ReplyApproval(BaseTenantModel):
    """
    Immutable audit history of human approval or rejection events on a reply draft.
    """
    reply_draft = models.ForeignKey(ReplyDraft, on_delete=models.CASCADE, related_name='approval_history')
    approver = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    from_state = models.CharField(max_length=32)
    to_state = models.CharField(max_length=32)
    reply_text_hash = models.CharField(max_length=64)
    notes = models.TextField(blank=True, default='')

    class Meta:
        verbose_name = 'Reply Approval Audit'
        verbose_name_plural = 'Reply Approval Audits'
        ordering = ['-created_at']

    def __str__(self):
        return f"Approval {self.from_state}->{self.to_state} by {self.approver.username} at {self.created_at}"

