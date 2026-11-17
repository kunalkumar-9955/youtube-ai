import logging
from celery import shared_task
from apps.channels.models import VideoDraft
from .services.seo_orchestrator import SEOOrchestrator

logger = logging.getLogger('tubepilot.tasks.seo')

@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def generate_seo_metadata_task(self, draft_id: str, topic: str, language: str = 'en', video_format: str = 'LONG_FORM'):
    """
    Asynchronously runs the SEO Orchestrator to generate titles, descriptions,
    tags, and quality evaluation for a draft.
    """
    logger.info("Executing generate_seo_metadata_task for draft: %s", draft_id)
    try:
        draft = VideoDraft.objects.get(id=draft_id)
        orchestrator = SEOOrchestrator()
        result = orchestrator.generate_full_seo_package(
            topic=topic,
            script_summary=draft.script,
            language=language,
            video_format=video_format,
            channel_name=draft.channel.title,
            organization=draft.organization,
            draft=draft
        )
        return {
            "status": "SUCCESS",
            "draft_id": draft_id,
            "seo_score": result.get('seo_score'),
            "selected_title": result.get('selected_title')
        }
    except VideoDraft.DoesNotExist:
        logger.error("VideoDraft %s not found", draft_id)
        return {"status": "FAILED", "error": "Draft not found"}
    except Exception as exc:
        logger.exception("Error generating SEO for draft %s: %s", draft_id, exc)
        raise self.retry(exc=exc)

