import logging
from celery import shared_task
from apps.automation_engine.models import AutomationWorkflow
from apps.automation_engine.services.workflow_orchestrator import AutomationOrchestrator

logger = logging.getLogger(__name__)

@shared_task(bind=True, max_retries=3)
def execute_automation_workflow_task(self, workflow_id: str, organization_id: str):
    """
    Asynchronously executes a scheduled automation workflow.
    """
    try:
        workflow = AutomationWorkflow.objects.get(id=workflow_id, organization_id=organization_id)
        orchestrator = AutomationOrchestrator()
        execution = orchestrator.execute_workflow(workflow)
        logger.info("Automation workflow %s completed with status %s", workflow.id, execution.status)
        return {
            'workflow_id': str(workflow.id),
            'execution_id': str(execution.execution_id),
            'status': execution.status
        }
    except Exception as exc:
        logger.error("Automation task failed for workflow %s: %s", workflow_id, str(exc))
        raise self.retry(exc=exc, countdown=60)

