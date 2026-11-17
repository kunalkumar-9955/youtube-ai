import os
import logging
from celery import shared_task

logger = logging.getLogger('tubepilot.tasks.media')

@shared_task(bind=True)
def render_video_draft_task(self, draft_id: str, force_offline_audio: bool = False):
    """
    Asynchronous Celery task orchestrating Phase 3 video synthesis:
    1. Speech generation (EdgeTTS / Offline).
    2. Visual scene card and thumbnail generation.
    3. Multi-scene MP4 assembly via official FFmpeg binary.
    4. Cryptographic SHA-256 hash binding and human approval locking.
    """
    logger.info("Executing video synthesis task for draft %s (offline_audio=%s)", draft_id, force_offline_audio)
    from apps.channels.models import VideoDraft
    from apps.media_engine.models import MediaAsset
    from apps.media_engine.video.ffmpeg_assembler import assemble_draft_video

    draft = VideoDraft.objects.filter(id=draft_id).first()
    if not draft:
        return {'status': 'error', 'detail': 'Draft not found'}

    res = assemble_draft_video(draft_id=draft_id, force_offline_audio=force_offline_audio)

    # Persist Final Cut MediaAsset
    MediaAsset.objects.create(
        organization=draft.organization,
        draft=draft,
        asset_type='FINAL_VIDEO',
        title=f"Rendered Cut: {draft.title}",
        file_path=res['video_file_path'],
        file_hash=res['video_file_hash'],
        duration_sec=res['duration_sec'],
        mime_type='video/mp4'
    )

    # Persist Thumbnail MediaAsset
    if 'thumbnail_path' in res and os.path.exists(res['thumbnail_path']):
        MediaAsset.objects.create(
            organization=draft.organization,
            draft=draft,
            asset_type='THUMBNAIL',
            title=f"Thumbnail: {draft.title}",
            file_path=res['thumbnail_path'],
            mime_type='image/png'
        )

    logger.info("Video synthesis complete for draft %s. Video hash: %s", draft_id, res['video_file_hash'])
    return res

