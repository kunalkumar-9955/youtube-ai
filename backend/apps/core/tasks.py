import time
import logging
from celery import shared_task

logger = logging.getLogger('tubepilot.tasks')

@shared_task(bind=True)
def add_test_task(self, x, y):
    """Simple verification task for Celery execution."""
    logger.info("Executing add_test_task(%s, %s)", x, y)
    return x + y

@shared_task(bind=True)
def execute_research_workflow_task(self, topic_id, organization_id, parent_draft_id=None, target_format=None):
    """
    Asynchronous Celery task orchestrating LangGraph research workflow.
    Integrated with central TaskLifecycleManager.
    """
    from apps.core.services.task_lifecycle import TaskLifecycleManager
    task_id = self.request.id or f"local-{topic_id}"
    TaskLifecycleManager.register_task(task_id, 'RESEARCH_WORKFLOW', organization_id=organization_id)
    TaskLifecycleManager.start_task(task_id)

    logger.info("Executing async research workflow for topic %s, org %s", topic_id, organization_id)
    # Import inside task to ensure clean Celery serialization
    from apps.ai_engine.workflows.graph import run_full_pipeline
    from apps.research.models import ResearchTopic
    
    topic = ResearchTopic.objects.filter(id=topic_id, organization_id=organization_id).first()
    if not topic:
        exc = ValueError(f"Topic {topic_id} not found in organization {organization_id}")
        TaskLifecycleManager.fail_task(task_id, exc, is_retryable=False)
        return {'status': 'error', 'detail': 'Topic not found'}

    topic.status = 'IN_PROGRESS'
    topic.save()

    try:
        result = run_full_pipeline(
            topic_title=topic.title,
            organization_id=organization_id,
            language=topic.target_language or 'en',
            parent_draft_id=parent_draft_id,
            target_format=target_format,
        )
        
        has_errors = bool(result.get('errors'))
        topic.status = 'COMPLETED' if not has_errors else 'FAILED'
        topic.save()

        if has_errors:
            err = RuntimeError("; ".join(result['errors']))
            TaskLifecycleManager.fail_task(
                task_id,
                err,
                is_retryable=False,
                metadata={
                    'topic_title': topic.title,
                    'failed_step': result.get('step_history', [])[-1] if result.get('step_history') else 'unknown',
                    'errors': result.get('errors', []),
                    'step_history': result.get('step_history', []),
                    'tokens_consumed': result.get('tokens_consumed', 0)
                }
            )
        else:
            rev = result.get('review_result') or {}
            TaskLifecycleManager.complete_task(
                task_id,
                {
                    'topic_title': topic.title,
                    'ideas_count': len(result.get('content_ideas', [])),
                    'script_title': result.get('script', {}).get('title') if result.get('script') else None,
                    'persisted_draft_id': result.get('persisted_draft_id'),
                    'persisted_script_version_id': result.get('persisted_script_version_id'),
                    'quality_score': rev.get('score_100'),
                    'quality_passed': rev.get('passed'),
                    'step_history': result.get('step_history', []),
                    'tokens_consumed': result.get('tokens_consumed', 0)
                }
            )

        return result
    except Exception as exc:
        topic.status = 'FAILED'
        topic.save()
        TaskLifecycleManager.fail_task(task_id, exc)
        raise exc


@shared_task(bind=True, max_retries=2)
def test_retry_failure_task(self, should_fail: bool = True):
    """Test task for verifying retry and failure handling."""
    logger.info("Executing test_retry_failure_task(should_fail=%s, retries=%s)", should_fail, self.request.retries)
    if should_fail:
        try:
            raise ValueError("Simulated verification exception for Celery retry audit.")
        except ValueError as exc:
            if self.request.retries < self.max_retries:
                logger.warning("Retrying test task, attempt %s of %s", self.request.retries + 1, self.max_retries)
                raise self.retry(exc=exc, countdown=1)
            raise exc
    return "Verification success"


