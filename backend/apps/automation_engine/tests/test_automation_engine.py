import pytest
from django.utils import timezone
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from apps.accounts.models import Organization, Membership
from apps.channels.models import YouTubeChannel, VideoDraft
from apps.automation_engine.models import AutomationWorkflow, AutomationExecution
from apps.automation_engine.services.workflow_orchestrator import AutomationOrchestrator
from apps.notifications.models import UserNotification

User = get_user_model()

@pytest.fixture
def automation_setup(db):
    user = User.objects.create_user(username='auto_lead', email='auto@tubepilot.io', password='TestPassword123!')
    org = Organization.objects.create(name='Auto Org', slug='auto-org')
    Membership.objects.create(user=user, organization=org, role='OWNER')
    channel = YouTubeChannel.objects.create(
        organization=org,
        channel_id='UC_TEST_AUTO_789',
        title='Automation Central',
        human_approval_required=True
    )
    client = APIClient()
    client.force_authenticate(user=user)
    return {
        'user': user,
        'org': org,
        'channel': channel,
        'client': client
    }

@pytest.mark.django_db
class TestAutomationEngine:

    def test_workflow_concurrency_lock(self, automation_setup):
        channel = automation_setup['channel']
        org = automation_setup['org']

        workflow = AutomationWorkflow.objects.create(
            organization=org,
            channel=channel,
            workflow_type='DAILY_COMMUNITY_REVIEW',
            name='Daily Community Monitor',
            execution_lock=True
        )

        orchestrator = AutomationOrchestrator()
        with pytest.raises(RuntimeError) as exc_info:
            orchestrator.execute_workflow(workflow)
        assert "execution lock active" in str(exc_info.value)

    def test_daily_community_review_workflow_execution(self, automation_setup):
        channel = automation_setup['channel']
        org = automation_setup['org']

        workflow = AutomationWorkflow.objects.create(
            organization=org,
            channel=channel,
            workflow_type='DAILY_COMMUNITY_REVIEW',
            name='Daily Community Review'
        )

        orchestrator = AutomationOrchestrator()
        execution = orchestrator.execute_workflow(workflow, manual=True)

        assert execution.status == 'SUCCESS'
        assert len(execution.step_logs) >= 2
        assert execution.items_processed > 0
        workflow.refresh_from_db()
        assert workflow.execution_lock is False
        assert workflow.last_run_at is not None

        # Verify notification created
        notifs = UserNotification.objects.filter(channel=channel)
        assert notifs.count() >= 1

    def test_publishing_readiness_workflow_execution(self, automation_setup):
        channel = automation_setup['channel']
        org = automation_setup['org']

        workflow = AutomationWorkflow.objects.create(
            organization=org,
            channel=channel,
            workflow_type='PUBLISHING_READINESS',
            name='Pre-Upload Readiness Verification'
        )

        orchestrator = AutomationOrchestrator()
        execution = orchestrator.execute_workflow(workflow, manual=True)

        assert execution.status == 'SUCCESS'
        assert any(step['step'] == 'VERIFY_PUBLISHING_READINESS' for step in execution.step_logs)

    def test_workflow_toggle_controls_api(self, automation_setup):
        client = automation_setup['client']
        channel = automation_setup['channel']
        org = automation_setup['org']

        workflow = AutomationWorkflow.objects.create(
            organization=org,
            channel=channel,
            workflow_type='WEEKLY_CHANNEL_INTELLIGENCE',
            name='Weekly Intelligence Monitor',
            is_paused=False
        )

        # Pause workflow
        res_pause = client.post(f"/api/v1/automations/workflows/{workflow.id}/toggle/", {'action': 'pause'}, format='json')
        assert res_pause.status_code == 200
        workflow.refresh_from_db()
        assert workflow.is_paused is True

        # Resume workflow
        res_resume = client.post(f"/api/v1/automations/workflows/{workflow.id}/toggle/", {'action': 'resume'}, format='json')
        assert res_resume.status_code == 200
        workflow.refresh_from_db()
        assert workflow.is_paused is False

