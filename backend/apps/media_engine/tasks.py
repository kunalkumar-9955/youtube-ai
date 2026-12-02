import os
import logging
from celery import shared_task
from apps.core.services.task_lifecycle import TaskLifecycleManager
from apps.core.services.resource_guard import HardwareResourceGuard

logger = logging.getLogger('tubepilot.tasks.media')

@shared_task(bind=True)
def render_video_draft_task(self, draft_id: str, force_offline_audio: bool = False):
    """
    Asynchronous Celery task orchestrating video synthesis:
    1. Pre-execution hardware resource admission check.
    2. Speech generation (EdgeTTS / Offline).
    3. Visual scene card and thumbnail generation.
    4. Multi-scene MP4 assembly via official FFmpeg binary.
    5. Cryptographic SHA-256 hash binding and human approval locking.
    """
    task_id = self.request.id or f"render-{draft_id}"
    logger.info("Executing video synthesis task for draft %s (offline_audio=%s)", draft_id, force_offline_audio)
    
    from apps.channels.models import VideoDraft
    from apps.media_engine.models import MediaAsset
    from apps.media_engine.video.ffmpeg_assembler import assemble_draft_video

    draft = VideoDraft.objects.filter(id=draft_id).first()
    if not draft:
        exc = ValueError(f"Draft '{draft_id}' not found.")
        TaskLifecycleManager.register_task(task_id, 'VIDEO_RENDER')
        TaskLifecycleManager.fail_task(task_id, exc, is_retryable=False)
        return {'status': 'error', 'detail': 'Draft not found'}

    TaskLifecycleManager.register_task(task_id, 'VIDEO_RENDER', organization_id=str(draft.organization.id))
    TaskLifecycleManager.start_task(task_id)

    # 1. Hardware resource guard check
    can_dispatch, reason = HardwareResourceGuard.can_dispatch_job('VIDEO_RENDER')
    if not can_dispatch:
        logger.warning("Video rendering blocked by resource guard: %s", reason)
        exc = RuntimeError(f"Resource guard blocked video rendering: {reason}")
        TaskLifecycleManager.fail_task(task_id, exc, is_retryable=True)
        return {'status': 'deferred', 'reason': reason}

    try:
        TaskLifecycleManager.update_progress(task_id, 25, {'step': 'audio_and_visual_generation'})
        res = assemble_draft_video(draft_id=draft_id, force_offline_audio=force_offline_audio)

        TaskLifecycleManager.update_progress(task_id, 75, {'step': 'persisting_media_assets'})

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

        TaskLifecycleManager.complete_task(task_id, {
            'video_hash': res['video_file_hash'],
            'duration_sec': res['duration_sec']
        })

        logger.info("Video synthesis complete for draft %s. Video hash: %s", draft_id, res['video_file_hash'])
        return res
    except Exception as exc:
        logger.error("Video synthesis failed for draft %s: %s", draft_id, exc)
        TaskLifecycleManager.fail_task(task_id, exc)
        raise exc


@shared_task(bind=True)
def preview_draft_visuals_task(self, draft_id: str, force_offline_visuals: bool = False):
    """
    Asynchronous Celery task executing universal scene visual selection, scoring,
    and contact sheet generation with per-scene progress updates.
    Never alters draft approval status, scripts, or existing rendered video files.
    """
    task_id = self.request.id or f"visual-preview-{draft_id}"
    logger.info("Executing visual preview task %s for draft %s (offline=%s)", task_id, draft_id, force_offline_visuals)

    from apps.channels.models import VideoDraft
    from apps.media_engine.video.ffmpeg_assembler import preview_draft_visuals

    draft = VideoDraft.objects.filter(id=draft_id).first()
    if not draft:
        exc = ValueError(f"Draft '{draft_id}' not found.")
        TaskLifecycleManager.register_task(task_id, 'VISUAL_PREVIEW', metadata={'draft_id': draft_id})
        TaskLifecycleManager.fail_task(task_id, exc, is_retryable=False)
        raise exc

    TaskLifecycleManager.register_task(
        task_id,
        'VISUAL_PREVIEW',
        organization_id=str(draft.organization.id),
        metadata={'draft_id': draft_id, 'step': 'starting'},
    )
    TaskLifecycleManager.start_task(task_id)

    def _on_progress(percent: int, step: str) -> None:
        TaskLifecycleManager.update_progress(task_id, percent, {'step': step, 'draft_id': draft_id})

    try:
        res = preview_draft_visuals(
            draft_id=draft_id,
            force_offline_visuals=force_offline_visuals,
            progress_callback=_on_progress,
        )
        TaskLifecycleManager.complete_task(task_id, {
            'step': 'completed',
            'draft_id': draft_id,
            'scene_count': len(res.get('visual_assets', [])),
            'average_score': (res.get('visual_quality_report') or {}).get('average_score'),
            'preview_result': res,
        })
        logger.info("Visual preview task %s completed for draft %s", task_id, draft_id)
        return res
    except Exception as exc:
        logger.error("Visual preview task %s failed for draft %s: %s", task_id, draft_id, exc)
        TaskLifecycleManager.fail_task(task_id, exc, metadata={'step': 'failed', 'draft_id': draft_id})
        raise exc
