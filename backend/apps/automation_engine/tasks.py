import logging
from celery import shared_task
from apps.automation_engine.models import AutomationWorkflow
from apps.automation_engine.services.workflow_orchestrator import AutomationOrchestrator
from apps.core.services.task_lifecycle import TaskLifecycleManager

logger = logging.getLogger(__name__)

@shared_task(bind=True, max_retries=3)
def execute_automation_workflow_task(self, workflow_id: str, organization_id: str):
    """
    Asynchronously executes a scheduled automation workflow.
    Integrated with TaskLifecycleManager and smart retry classification.
    """
    task_id = self.request.id or f"wf-{workflow_id}"
    TaskLifecycleManager.register_task(task_id, 'AUTOMATION_WORKFLOW', organization_id=organization_id)
    TaskLifecycleManager.start_task(task_id)

    try:
        workflow = AutomationWorkflow.objects.filter(id=workflow_id, organization_id=organization_id).first()
        if not workflow:
            exc = ValueError(f"AutomationWorkflow '{workflow_id}' not found in organization '{organization_id}'.")
            TaskLifecycleManager.fail_task(task_id, exc, is_retryable=False)
            raise exc

        orchestrator = AutomationOrchestrator()
        execution = orchestrator.execute_workflow(workflow)
        logger.info("Automation workflow %s completed with status %s", workflow.id, execution.status)

        if execution.status == 'FAILED':
            exc = RuntimeError(f"Workflow execution {execution.execution_id} ended with status FAILED.")
            TaskLifecycleManager.fail_task(task_id, exc, is_retryable=False)
        else:
            TaskLifecycleManager.complete_task(task_id, {
                'execution_id': str(execution.execution_id),
                'workflow_name': workflow.name
            })

        return {
            'workflow_id': str(workflow.id),
            'execution_id': str(execution.execution_id),
            'status': execution.status
        }
    except Exception as exc:
        logger.error("Automation task failed for workflow %s: %s", workflow_id, str(exc))

        # Check if error is transient/retryable
        if TaskLifecycleManager.is_retryable(exc) and self.request.retries < self.max_retries:
            TaskLifecycleManager.retry_task(task_id, exc, self.request.retries + 1)
            raise self.retry(exc=exc, countdown=min(60 * (2 ** self.request.retries), 300))

        # Non-retryable permanent failure or max retries exhausted
        TaskLifecycleManager.fail_task(task_id, exc, is_retryable=False)
        raise exc
