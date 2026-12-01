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

