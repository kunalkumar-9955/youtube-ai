import logging
import time
from typing import Optional, Dict, Any
from django.utils import timezone
from apps.core.models import TaskExecution, SystemIncident
from apps.accounts.models import Organization

logger = logging.getLogger('tubepilot.task_lifecycle')

PERMANENT_EXCEPTIONS = (
    ValueError,
    KeyError,
    TypeError,
    AttributeError,
    PermissionError,
    NotImplementedError,
)

RETRYABLE_EXCEPTION_TYPES = (
    TimeoutError,
    ConnectionError,
    ConnectionResetError,
    ConnectionRefusedError,
    ConnectionAbortedError,
)

try:
    from django.core.exceptions import ValidationError, ObjectDoesNotExist, PermissionDenied
    PERMANENT_EXCEPTIONS += (ValidationError, ObjectDoesNotExist, PermissionDenied)
except ImportError:
    pass

try:
    from rest_framework.exceptions import APIException, NotFound
    PERMANENT_EXCEPTIONS += (APIException, NotFound)
except ImportError:
    pass


class TaskLifecycleManager:
    """
    Central service governing the lifecycle of all asynchronous tasks.
    Enforces status updates, retry tracking, failure auditing, and prevents runaway retries.
    """

    @classmethod
    def is_retryable(cls, exc: Exception) -> bool:
        """
        Determines whether an exception is transient (retryable) or permanent (non-retryable).
        """
        if isinstance(exc, RETRYABLE_EXCEPTION_TYPES):
            return True
        if isinstance(exc, PERMANENT_EXCEPTIONS):
            return False
        # Known retryable exceptions by text or class name
        exc_str = f"{exc.__class__.__name__} {str(exc)}".lower()
        if 'timeout' in exc_str or 'connection' in exc_str or 'network' in exc_str or 'temporary' in exc_str:
            return True
        return False

    @classmethod
    def register_task(
        cls,
        task_id: str,
        task_type: str,
        organization_id: Optional[str] = None,
        user=None,
        max_retries: int = 3,
        metadata: Optional[Dict[str, Any]] = None
    ) -> TaskExecution:
        org = None
        if organization_id:
            org = Organization.objects.filter(id=organization_id).first()

        task, created = TaskExecution.objects.update_or_create(
            task_id=task_id,
            defaults={
                'task_type': task_type,
                'organization': org,
                'status': 'PENDING',
                'initiated_by': user if user and user.is_authenticated else None,
                'max_retries': max_retries,
                'metadata': metadata or {},
            }
        )
        return task

    @classmethod
    def start_task(cls, task_id: str) -> Optional[TaskExecution]:
        task = TaskExecution.objects.filter(task_id=task_id).first()
        if task:
            task.status = 'RUNNING'
            task.started_at = timezone.now()
            task.last_updated_at = timezone.now()
            task.save(update_fields=['status', 'started_at', 'updated_at'])
        return task

    @classmethod
    def update_progress(cls, task_id: str, percent: int, metadata: Optional[Dict[str, Any]] = None) -> Optional[TaskExecution]:
        task = TaskExecution.objects.filter(task_id=task_id).first()
        if task:
            task.progress_percent = min(max(percent, 0), 100)
            task.last_updated_at = timezone.now()
            if metadata:
                task.metadata.update(metadata)
            task.save(update_fields=['progress_percent', 'metadata', 'updated_at'])
        return task

    @classmethod
    def retry_task(cls, task_id: str, exc: Exception, retry_count: int) -> Optional[TaskExecution]:
        task = TaskExecution.objects.filter(task_id=task_id).first()
        if task:
            task.status = 'RETRYING'
            task.retry_count = retry_count
            task.error_summary = f"[Retry {retry_count}] {str(exc)[:500]}"
            task.is_retryable = cls.is_retryable(exc)
            task.last_updated_at = timezone.now()
            task.save(update_fields=['status', 'retry_count', 'error_summary', 'is_retryable', 'updated_at'])
        return task

    @classmethod
    def complete_task(cls, task_id: str, result_metadata: Optional[Dict[str, Any]] = None) -> Optional[TaskExecution]:
        task = TaskExecution.objects.filter(task_id=task_id).first()
        if task:
            now = timezone.now()
            task.status = 'COMPLETED'
            task.completed_at = now
            task.progress_percent = 100
            task.last_updated_at = now
            if task.started_at:
                task.duration_sec = round((now - task.started_at).total_seconds(), 2)
            if result_metadata:
                task.metadata.update(result_metadata)
            task.save(update_fields=['status', 'completed_at', 'progress_percent', 'duration_sec', 'metadata', 'updated_at'])
        return task

    @classmethod
    def fail_task(cls, task_id: str, exc: Exception, is_retryable: Optional[bool] = None, metadata: Optional[Dict[str, Any]] = None) -> Optional[TaskExecution]:
        task = TaskExecution.objects.filter(task_id=task_id).first()
        if task:
            now = timezone.now()
            task.status = 'FAILED'
            task.completed_at = now
            task.last_updated_at = now
            if task.started_at:
                task.duration_sec = round((now - task.started_at).total_seconds(), 2)
            retryable = is_retryable if is_retryable is not None else cls.is_retryable(exc)
            task.is_retryable = retryable
            task.error_summary = str(exc)[:1000]
            if metadata:
                task.metadata.update(metadata)
            task.save(update_fields=['status', 'completed_at', 'duration_sec', 'is_retryable', 'error_summary', 'metadata', 'updated_at'])

            # Log incident if task failed permanently
            try:
                SystemIncident.objects.create(
                    organization=task.organization,
                    severity='HIGH' if not retryable else 'MEDIUM',
                    category='WORKER_FAILURE',
                    title=f"Task Failure: {task.task_type}",
                    description=f"Task {task.task_id} failed with error: {str(exc)[:500]}",
                    component=task.task_type,
                    status='OPEN'
                )
            except Exception as inc_err:
                logger.error("Failed to create incident for failed task: %s", inc_err)

        return task

