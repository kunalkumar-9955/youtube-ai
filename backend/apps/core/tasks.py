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
def execute_research_workflow_task(self, topic_id, organization_id):
    """
    Asynchronous Celery task orchestrating LangGraph research workflow.
    """
    logger.info("Executing async research workflow for topic %s, org %s", topic_id, organization_id)
    # Import inside task to ensure clean Celery serialization
    from apps.ai_engine.workflows.graph import run_full_pipeline
    from apps.research.models import ResearchTopic
    
    topic = ResearchTopic.objects.filter(id=topic_id, organization_id=organization_id).first()
    if not topic:
        return {'status': 'error', 'detail': 'Topic not found'}

    topic.status = 'IN_PROGRESS'
    topic.save()

    result = run_full_pipeline(
        topic_title=topic.title,
        organization_id=organization_id,
        language=topic.target_language or 'en'
    )
    
    topic.status = 'COMPLETED' if not result.get('errors') else 'FAILED'
    topic.save()
    return result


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


