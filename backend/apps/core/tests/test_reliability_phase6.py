import pytest
from django.urls import reverse
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework import status

from apps.accounts.models import Organization, Membership
from apps.core.models import TaskExecution, SystemIncident
from apps.core.services.health_registry import ServiceHealthRegistry
from apps.core.services.task_lifecycle import TaskLifecycleManager
from apps.core.services.task_recovery import TaskRecoveryService
from apps.core.services.resource_guard import HardwareResourceGuard
from apps.core.utils import get_request_organization

User = get_user_model()

@pytest.mark.django_db
class TestReliabilityAndObservability:
    def setup_method(self):
        self.client = APIClient()
        self.user_a = User.objects.create_user(username='tenant_a_user', password='Password123!')
        self.org_a = Organization.objects.create(name='Tenant A Org')
        Membership.objects.create(user=self.user_a, organization=self.org_a, role='OWNER')

        self.user_b = User.objects.create_user(username='tenant_b_user', password='Password123!')
        self.org_b = Organization.objects.create(name='Tenant B Org')
        Membership.objects.create(user=self.user_b, organization=self.org_b, role='OWNER')

        self.client.force_authenticate(user=self.user_a)

    def test_liveness_and_readiness_probes(self):
        # Liveness
        live_res = self.client.get(reverse('health_liveness'))
        assert live_res.status_code == status.HTTP_200_OK
        assert live_res.json()['status'] == 'UP'

        # Readiness
        ready_res = self.client.get(reverse('health_readiness'))
        assert ready_res.status_code == status.HTTP_200_OK
        assert ready_res.json()['status'] == 'READY'

        # Service Registry
        svc_res = self.client.get(reverse('health_services'))
        assert svc_res.status_code == status.HTTP_200_OK
        data = svc_res.json()
        assert 'services' in data
        assert len(data['services']) >= 10
        services_map = {s['service']: s['status'] for s in data['services']}
        assert 'PostgreSQL' in services_map
        assert 'Redis Broker' in services_map
        assert 'FFmpeg Video Assembler' in services_map

    def test_task_lifecycle_manager(self):
        task_id = "test-task-12345"
        # 1. Register
        task = TaskLifecycleManager.register_task(
            task_id=task_id,
            task_type='SEO_GENERATION',
            organization_id=str(self.org_a.id),
            user=self.user_a
        )
        assert task.status == 'PENDING'

        # 2. Start
        TaskLifecycleManager.start_task(task_id)
        task.refresh_from_db()
        assert task.status == 'RUNNING'
        assert task.started_at is not None

        # 3. Progress
        TaskLifecycleManager.update_progress(task_id, 50, {'step': 'analyzing_keywords'})
        task.refresh_from_db()
        assert task.progress_percent == 50
        assert task.metadata.get('step') == 'analyzing_keywords'

        # 4. Complete
        TaskLifecycleManager.complete_task(task_id, {'keywords_generated': 12})
        task.refresh_from_db()
        assert task.status == 'COMPLETED'
        assert task.progress_percent == 100
        assert task.completed_at is not None

    def test_exception_classification_prevents_permanent_retry(self):
        # Permanent errors
        assert not TaskLifecycleManager.is_retryable(ValueError("Invalid argument"))
        assert not TaskLifecycleManager.is_retryable(KeyError("missing_field"))
        assert not TaskLifecycleManager.is_retryable(TypeError("bad type"))

        # Retryable errors
        assert TaskLifecycleManager.is_retryable(ConnectionError("Connection timed out to host"))
        assert TaskLifecycleManager.is_retryable(TimeoutError("Read operation timed out"))

    def test_task_recovery_and_publishing_safety_lockout(self):
        # 1. Abandoned background task
        bg_task = TaskLifecycleManager.register_task(
            task_id="abandoned-bg-job",
            task_type='RESEARCH_WORKFLOW',
            organization_id=str(self.org_a.id)
        )
        TaskLifecycleManager.start_task(bg_task.task_id)

        # 2. Abandoned publishing task
        pub_task = TaskLifecycleManager.register_task(
            task_id="abandoned-pub-job",
            task_type='apps.publishing.tasks.execute_scheduled_upload_task',
            organization_id=str(self.org_a.id)
        )
        TaskLifecycleManager.start_task(pub_task.task_id)

        # Run recovery with 0 timeout minutes to immediately process
        recovery_summary = TaskRecoveryService.recover_tasks(timeout_minutes=0)
        assert recovery_summary['recovered_count'] >= 1
        assert recovery_summary['safety_lockout_count'] >= 1

        bg_task.refresh_from_db()
        assert bg_task.status == 'TIMEOUT'

        pub_task.refresh_from_db()
        assert pub_task.status == 'FAILED'
        assert "SAFETY LOCKOUT" in pub_task.error_summary

    def test_system_incident_triage_flow(self):
        # 1. Create incident
        inc_url = reverse('system_incidents')
        create_res = self.client.post(inc_url, {
            'title': 'Test GPU Anomaly',
            'severity': 'HIGH',
            'category': 'SYSTEM',
            'component': 'HardwareMonitor',
            'description': 'GPU VRAM spike observed during test.'
        }, format='json')
        assert create_res.status_code == status.HTTP_201_CREATED
        inc_id = create_res.json()['id']

        # 2. Acknowledge
        ack_url = reverse('incident_acknowledge', kwargs={'pk': inc_id})
        ack_res = self.client.post(ack_url)
        assert ack_res.status_code == status.HTTP_200_OK
        assert ack_res.json()['status'] == 'ACKNOWLEDGED'

        # 3. Resolve
        res_url = reverse('incident_resolve', kwargs={'pk': inc_id})
        resolve_res = self.client.post(res_url, {'notes': 'VRAM normalized after job complete.'}, format='json')
        assert resolve_res.status_code == status.HTTP_200_OK
        assert resolve_res.json()['status'] == 'RESOLVED'
        assert resolve_res.json()['resolution_notes'] == 'VRAM normalized after job complete.'

    def test_cross_tenant_isolation_denies_unauthorized_access(self):
        # Create incident belonging to Tenant B
        incident_b = SystemIncident.objects.create(
            organization=self.org_b,
            title='Tenant B Incident',
            severity='LOW',
            category='DATABASE'
        )

        # Tenant A user attempts to acknowledge Tenant B incident
        ack_url = reverse('incident_acknowledge', kwargs={'pk': incident_b.id})
        res = self.client.post(ack_url)
        assert res.status_code == status.HTTP_403_FORBIDDEN

    def test_hardware_resource_guard_and_admission_control(self):
        metrics = HardwareResourceGuard.get_hardware_metrics()
        assert 'cpu' in metrics
        assert 'ram' in metrics
        assert 'disk' in metrics
        assert 'gpu' in metrics
        assert metrics['ram']['available_gb'] > 0

        # Video render admission check
        can_dispatch, reason = HardwareResourceGuard.can_dispatch_job('VIDEO_RENDER')
        assert isinstance(can_dispatch, bool)
        assert isinstance(reason, str)

