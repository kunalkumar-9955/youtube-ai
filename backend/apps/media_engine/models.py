import os
import hashlib
from django.db import models
from apps.core.models import BaseTenantModel

class MediaAsset(BaseTenantModel):
    """
    Tracks local generated media assets (voiceovers, thumbnails, scene slides, final MP4 cuts)
    with strict multi-tenant boundary and cryptographic file integrity hashes.
    """
    ASSET_TYPES = [
        ('AUDIO_TRACK', 'Voiceover Audio'),
        ('THUMBNAIL', 'Video Thumbnail'),
        ('SCENE_SLIDE', 'Scene Storyboard Visual'),
        ('FINAL_VIDEO', 'Rendered Final Cut (MP4)'),
    ]

    draft = models.ForeignKey(
        'channels.VideoDraft',
        on_delete=models.CASCADE,
        related_name='media_assets',
        null=True,
        blank=True
    )
    asset_type = models.CharField(max_length=32, choices=ASSET_TYPES)
    title = models.CharField(max_length=255, blank=True, default='')
    file_path = models.CharField(max_length=1000)
    file_hash = models.CharField(max_length=64, blank=True, default='')
    duration_sec = models.FloatField(null=True, blank=True)
    file_size_bytes = models.BigIntegerField(default=0)
    resolution = models.CharField(max_length=32, blank=True, default='')
    mime_type = models.CharField(max_length=64, blank=True, default='')
    source_metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        verbose_name = 'Media Asset'
        verbose_name_plural = 'Media Assets'
        ordering = ['-created_at']

    def calculate_hash(self) -> str:
        if not self.file_path or not os.path.exists(self.file_path):
            return ''
        hasher = hashlib.sha256()
        with open(self.file_path, 'rb') as f:
            while chunk := f.read(65536):
                hasher.update(chunk)
        return hasher.hexdigest()

    def save(self, *args, **kwargs):
        if self.file_path and os.path.exists(self.file_path):
            if not self.file_hash:
                self.file_hash = self.calculate_hash()
            if not self.file_size_bytes:
                self.file_size_bytes = os.path.getsize(self.file_path)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"[{self.asset_type}] {self.title or self.file_path}"


class VisualOperation(BaseTenantModel):
    """
    Auditable state machine tracking every visual intelligence preview, replace, regenerate,
    and accept operation along with retry counts, error diagnostics, recovery steps, and
    contact-sheet versioning.
    """
    STATUS_CHOICES = [
        ('QUEUED', 'Queued'),
        ('SEARCHING', 'Searching Providers'),
        ('EVALUATING', 'Evaluating Candidates'),
        ('DOWNLOADING', 'Downloading Asset'),
        ('VALIDATING', 'Validating Image & License'),
        ('PERSISTING', 'Persisting Mapping'),
        ('REFRESHING_PREVIEW', 'Refreshing Contact Sheet'),
        ('COMPLETED', 'Completed'),
        ('FAILED', 'Failed'),
        ('NEEDS_MANUAL_ACTION', 'Needs Manual Action'),
    ]

    draft = models.ForeignKey(
        'channels.VideoDraft',
        on_delete=models.CASCADE,
        related_name='visual_operations',
        db_index=True,
    )
    scene_number = models.PositiveIntegerField(null=True, blank=True)
    action = models.CharField(max_length=32, db_index=True)
    idempotency_key = models.CharField(max_length=128, blank=True, default='', db_index=True)
    search_query = models.TextField(blank=True, default='')
    resolved_queries = models.JSONField(default=list, blank=True)
    provider = models.CharField(max_length=64, blank=True, default='')
    previous_asset_id = models.CharField(max_length=128, blank=True, default='')
    previous_source_url = models.CharField(max_length=1000, blank=True, default='')
    new_asset_id = models.CharField(max_length=128, blank=True, default='')
    attempted_asset_url = models.CharField(max_length=1000, blank=True, default='')
    license_name = models.CharField(max_length=128, blank=True, default='')
    quality_score = models.FloatField(null=True, blank=True)
    contact_sheet_hash = models.CharField(max_length=64, blank=True, default='')
    contact_sheet_version = models.PositiveIntegerField(default=0)
    source_metadata = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=32, choices=STATUS_CHOICES, default='QUEUED', db_index=True)
    retry_count = models.PositiveIntegerField(default=0)
    error_code = models.CharField(max_length=64, blank=True, default='')
    error_message = models.TextField(blank=True, default='')
    recovery_actions = models.JSONField(default=list, blank=True)
    manual_action_hint = models.TextField(blank=True, default='')
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = 'Visual Operation'
        verbose_name_plural = 'Visual Operations'
        ordering = ['-created_at']

    def __str__(self):
        scene_label = f"Scene {self.scene_number}" if self.scene_number else "All Scenes"
        return f"[{self.action.upper()} • {scene_label}] {self.status} ({self.id})"

