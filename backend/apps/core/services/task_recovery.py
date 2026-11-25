import logging
from datetime import timedelta
from typing import List, Dict, Any
from django.utils import timezone
from apps.core.models import TaskExecution, SystemIncident

logger = logging.getLogger('tubepilot.task_recovery')

# Tasks that must NEVER be blindly rerun due to public side-effects or approval requirements
NON_RECOVERABLE_TASK_TYPES = [
    'apps.publishing.tasks.execute_scheduled_upload_task',
    'execute_scheduled_upload_task',
    'publish_video_task',
    'reply_comment_public_task',
]

class TaskRecoveryService:
    """
    Identifies abandoned or stuck asynchronous tasks following worker restarts or crashes,
    and executes safe remediation without risking duplicate external actions.
    """

    @classmethod
    def identify_stuck_tasks(cls, timeout_minutes: int = 45) -> List[TaskExecution]:
        """
        Finds tasks stuck in RUNNING or RETRYING state where updated_at exceeds threshold.
        """
        threshold = timezone.now() - timedelta(minutes=timeout_minutes)
        stuck_tasks = list(TaskExecution.objects.filter(
            status__in=['RUNNING', 'RETRYING'],
            updated_at__lt=threshold
        ))
        return stuck_tasks

    @classmethod
    def recover_tasks(cls, timeout_minutes: int = 45) -> Dict[str, Any]:
        """
        Safely scans and remediates stuck tasks.
        Marks abandoned tasks as TIMEOUT.
        Never auto-reruns publishing or irreversible public actions.
        """
        stuck_tasks = cls.identify_stuck_tasks(timeout_minutes=timeout_minutes)
        remediated = []
        skipped_safety = []

        for task in stuck_tasks:
            # Safety check: Never blindly auto-rerun publishing tasks
            if any(non_rec in task.task_type for non_rec in NON_RECOVERABLE_TASK_TYPES):
                task.status = 'FAILED'
                task.is_stuck = True
                task.error_summary = (
                    "SAFETY LOCKOUT: Task was abandoned or timed out. "
                    "Automatic rerun was BLOCKED because this task involves publishing or public actions. "
                    "Manual human operator inspection required."
                )
                task.completed_at = timezone.now()
                task.save(update_fields=['status', 'is_stuck', 'error_summary', 'completed_at', 'updated_at'])
                skipped_safety.append(task.task_id)

                # Raise Critical Incident
                SystemIncident.objects.create(
                    organization=task.organization,
                    severity='CRITICAL',
                    category='WORKER_FAILURE',
                    title=f"Abandoned Publishing Task: {task.task_type}",
                    description=f"Task {task.task_id} timed out. Auto-rerun locked out for safety.",
                    component='PublishingGateway',
                    status='OPEN'
                )
                continue

            # General tasks (e.g. research, SEO generation, sentiment analysis)
            task.status = 'TIMEOUT'
            task.is_stuck = True
            task.error_summary = f"Task timed out after {timeout_minutes} minutes without worker heartbeat (possible worker restart)."
            task.completed_at = timezone.now()
            task.save(update_fields=['status', 'is_stuck', 'error_summary', 'completed_at', 'updated_at'])
            remediated.append(task.task_id)

            SystemIncident.objects.create(
                organization=task.organization,
                severity='MEDIUM',
                category='WORKER_FAILURE',
                title=f"Stuck Task Recovered: {task.task_type}",
                description=f"Task {task.task_id} marked as TIMEOUT by TaskRecoveryService.",
                component=task.task_type,
                status='OPEN'
            )

        logger.info("Task recovery completed: %d tasks timed out, %d locked out for safety", len(remediated), len(skipped_safety))
        return {
            'recovered_count': len(remediated),
            'safety_lockout_count': len(skipped_safety),
            'recovered_tasks': remediated,
            'safety_locked_tasks': skipped_safety
        }

