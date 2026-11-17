import logging
from celery import shared_task
from django.utils import timezone
from apps.channels.models import VideoDraft
from .models import PublishingSchedule, PublishingAuditLog
from .services.approval_gateway import HumanApprovalGateway
from .services.upload_engine import YouTubeUploadEngine

logger = logging.getLogger('tubepilot.tasks.publishing')

@shared_task(bind=True, max_retries=2, default_retry_delay=60)
def execute_scheduled_upload_task(self, schedule_id: str):
    """
    Executes a scheduled publication task.
    CRITICAL RULE: Validates human approval immediately before execution.
    If approval was revoked or hash altered, publication is aborted.
    """
    logger.info("Executing scheduled upload task for schedule: %s", schedule_id)
    try:
        schedule = PublishingSchedule.objects.get(id=schedule_id)
        if schedule.status != 'SCHEDULED':
            logger.info("Schedule %s is in state '%s'; skipping execution.", schedule_id, schedule.status)
            return {"status": "SKIPPED", "reason": f"Status is {schedule.status}"}

        draft = schedule.draft
        gateway = HumanApprovalGateway()

        # Immediate gatekeeper verification
        is_safe, reason = gateway.verify_upload_safety(draft, target_visibility=schedule.visibility)
        if not is_safe:
            schedule.cancel(f"Pre-upload safety gate failed: {reason}")
            PublishingAuditLog.objects.create(
                organization=draft.organization,
                draft=draft,
                event_type='APPROVAL_REVOKED',
                details={'reason': reason, 'schedule_id': schedule_id}
            )
            return {"status": "ABORTED", "reason": reason}

        schedule.status = 'IN_PROGRESS'
        schedule.save()

        # Execute upload
        engine = YouTubeUploadEngine()
        session = engine.execute_upload(
            draft=draft,
            target_visibility=schedule.visibility,
            user=schedule.created_by
        )

        schedule.status = 'COMPLETED'
        schedule.save()

        return {
            "status": "SUCCESS",
            "schedule_id": schedule_id,
            "session_id": str(session.id),
            "youtube_video_id": session.youtube_video_id
        }

    except PublishingSchedule.DoesNotExist:
        logger.error("PublishingSchedule %s not found", schedule_id)
        return {"status": "FAILED", "error": "Schedule not found"}
    except Exception as exc:
        logger.exception("Publishing execution failed for schedule %s: %s", schedule_id, exc)
        if 'schedule' in locals():
            schedule.status = 'FAILED'
            schedule.cancellation_reason = f"Execution error: {str(exc)}"
            schedule.save()
        raise self.retry(exc=exc)

