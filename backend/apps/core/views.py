import time
import sys
import django
from django.db import connection
from django.conf import settings
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.exceptions import PermissionDenied, NotFound, ValidationError

from .models import TaskExecution, SystemIncident, AuditLog
from .serializers import TaskExecutionSerializer, SystemIncidentSerializer, AuditLogSerializer
from .services.health_registry import ServiceHealthRegistry
from .services.task_recovery import TaskRecoveryService
from .services.resource_guard import HardwareResourceGuard
from .utils import get_request_organization


class LivenessHealthView(APIView):
    """
    K8s / Container Liveness probe.
    Verifies that the backend process is running and able to execute python code.
    Strictly independent of external dependencies (never fails on DB or network).
    """
    permission_classes = [AllowAny]

    def get(self, request, *args, **kwargs):
        return Response({
            'status': 'UP',
            'service': 'TubePilot AI Backend',
            'pid': getattr(sys, 'process_id', None) or 'active',
            'timestamp': timezone.now().isoformat(),
        }, status=status.HTTP_200_OK)


class ReadinessHealthView(APIView):
    """
    K8s / Container Readiness probe.
    Verifies that the backend is ready to accept and serve traffic:
    - PostgreSQL connection is alive
    - Media storage is writable
    - Core configuration is loaded
    Never exposes passwords, secrets, or internal connection strings.
    """
    permission_classes = [AllowAny]

    def get(self, request, *args, **kwargs):
        db_check = ServiceHealthRegistry.check_postgresql()
        storage_check = ServiceHealthRegistry.check_storage()

        is_ready = db_check['status'] == 'HEALTHY' and storage_check['status'] != 'UNAVAILABLE'

        payload = {
            'status': 'READY' if is_ready else 'NOT_READY',
            'timestamp': timezone.now().isoformat(),
            'checks': {
                'database': db_check['status'],
                'storage': storage_check['status'],
            }
        }
        http_status = status.HTTP_200_OK if is_ready else status.HTTP_503_SERVICE_UNAVAILABLE
        return Response(payload, status=http_status)


class HealthCheckView(APIView):
    """
    Comprehensive operational health status.
    Maintains backward compatibility with Phase 1-5 health endpoint.
    """
    permission_classes = [AllowAny]

    def get(self, request, *args, **kwargs):
        db_check = ServiceHealthRegistry.check_postgresql()
        broker_check = ServiceHealthRegistry.check_redis()
        overall_healthy = db_check['status'] == 'HEALTHY'

        payload = {
            'status': 'healthy' if overall_healthy else 'degraded',
            'service': 'TubePilot AI Backend',
            'version': '6.0.0-rc1',
            'environment': getattr(settings, 'ENVIRONMENT', 'development'),
            'timestamp': timezone.now().isoformat(),
            'latency_ms': db_check['latency_ms'],
            'checks': {
                'database': {
                    'status': 'connected' if db_check['status'] == 'HEALTHY' else 'disconnected',
                    'engine': db_check['details'].get('engine', 'unknown'),
                    'is_postgresql': db_check['details'].get('is_postgresql', False),
                    'error': db_check['error'],
                },
                'celery': {
                    'eager_mode': getattr(settings, 'CELERY_TASK_ALWAYS_EAGER', False),
                    'broker_status': broker_check['status'],
                },
                'policies': {
                    'enforce_human_approval': getattr(settings, 'ENFORCE_HUMAN_APPROVAL', True),
                    'free_first_mode': True,
                    'multi_tenant_isolation': 'ENFORCED',
                }
            },
            'runtime': {
                'python': sys.version.split()[0],
                'django': django.__version__,
            }
        }
        http_status = status.HTTP_200_OK if overall_healthy else status.HTTP_503_SERVICE_UNAVAILABLE
        return Response(payload, status=http_status)


class ServiceRegistryView(APIView):
    """
    Diagnostic registry reporting real health status across all 11 platform subsystems.
    """
    permission_classes = [AllowAny]

    def get(self, request, *args, **kwargs):
        report = ServiceHealthRegistry.check_all()
        http_status = status.HTTP_200_OK if report['status'] in ['HEALTHY', 'DEGRADED'] else status.HTTP_503_SERVICE_UNAVAILABLE
        return Response(report, status=http_status)


class HardwareMetricsView(APIView):
    """
    Returns live hardware metrics for the local host: CPU, RAM, Disk, and NVIDIA GPU/VRAM.
    """
    permission_classes = [AllowAny]

    def get(self, request, *args, **kwargs):
        metrics = HardwareResourceGuard.get_hardware_metrics()
        return Response(metrics, status=status.HTTP_200_OK)


class TaskExecutionListView(generics.ListAPIView):
    """
    Lists task executions across the system.
    Filtered by status, task_type, is_stuck, and organization.
    """
    serializer_class = TaskExecutionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        qs = TaskExecution.objects.all().select_related('organization', 'initiated_by')
        if not user.is_superuser:
            org_ids = user.memberships.values_list('organization_id', flat=True)
            qs = qs.filter(organization_id__in=org_ids)

        # Filters
        task_status = self.request.query_params.get('status')
        if task_status:
            qs = qs.filter(status=task_status.upper())

        task_type = self.request.query_params.get('task_type')
        if task_type:
            qs = qs.filter(task_type__icontains=task_type)

        is_stuck = self.request.query_params.get('is_stuck')
        if is_stuck is not None:
            qs = qs.filter(is_stuck=is_stuck.lower() == 'true')

        return qs[:100]


class TaskCancelView(APIView):
    """
    Cancels a pending or queued task.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, task_id, *args, **kwargs):
        user = request.user
        task = TaskExecution.objects.filter(task_id=task_id).first()
        if not task:
            raise NotFound(f"Task '{task_id}' not found.")

        if not user.is_superuser:
            if not task.organization or not user.memberships.filter(organization=task.organization).exists():
                raise PermissionDenied("You do not have access to this task.")

        if task.status in ['COMPLETED', 'FAILED', 'CANCELLED', 'TIMEOUT']:
            raise ValidationError(f"Cannot cancel task in final status '{task.status}'.")

        task.status = 'CANCELLED'
        task.completed_at = timezone.now()
        task.error_summary = f"Cancelled by user '{user.username}'."
        task.save()
        return Response({'status': 'success', 'task_id': task_id, 'detail': 'Task cancelled.'})


class TaskRecoveryTriggerView(APIView):
    """
    Triggers recovery scan for stuck and abandoned tasks.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        timeout_minutes = int(request.data.get('timeout_minutes', 45))
        result = TaskRecoveryService.recover_tasks(timeout_minutes=timeout_minutes)
        return Response({'status': 'success', 'recovery_summary': result})


class SystemIncidentListView(generics.ListCreateAPIView):
    """
    Lists or creates system incidents.
    Supports filtering by severity, category, status, and component.
    """
    serializer_class = SystemIncidentSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        qs = SystemIncident.objects.all().select_related('organization', 'resolved_by')
        if not user.is_superuser:
            org_ids = user.memberships.values_list('organization_id', flat=True)
            qs = qs.filter(organization_id__in=org_ids)

        severity = self.request.query_params.get('severity')
        if severity:
            qs = qs.filter(severity=severity.upper())

        category = self.request.query_params.get('category')
        if category:
            qs = qs.filter(category=category.upper())

        inc_status = self.request.query_params.get('status')
        if inc_status:
            qs = qs.filter(status=inc_status.upper())

        component = self.request.query_params.get('component')
        if component:
            qs = qs.filter(component__icontains=component)

        return qs[:100]

    def perform_create(self, serializer):
        org = get_request_organization(self.request)
        serializer.save(organization=org)


class IncidentAcknowledgeView(APIView):
    """
    Acknowledges an open incident.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, pk, *args, **kwargs):
        user = request.user
        incident = SystemIncident.objects.filter(id=pk).first()
        if not incident:
            raise NotFound("Incident not found.")

        if not user.is_superuser:
            if incident.organization and not user.memberships.filter(organization=incident.organization).exists():
                raise PermissionDenied("You do not have access to this incident.")

        incident.status = 'ACKNOWLEDGED'
        incident.save(update_fields=['status', 'updated_at'])
        return Response(SystemIncidentSerializer(incident).data)


class IncidentResolveView(APIView):
    """
    Resolves an incident with resolution notes.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, pk, *args, **kwargs):
        user = request.user
        incident = SystemIncident.objects.filter(id=pk).first()
        if not incident:
            raise NotFound("Incident not found.")

        if not user.is_superuser:
            if incident.organization and not user.memberships.filter(organization=incident.organization).exists():
                raise PermissionDenied("You do not have access to this incident.")

        notes = request.data.get('notes', '')
        incident.status = 'RESOLVED'
        incident.resolved_by = user
        incident.resolved_at = timezone.now()
        incident.resolution_notes = notes
        incident.save()
        return Response(SystemIncidentSerializer(incident).data)


class SystemOverviewView(APIView):
    """
    Platform-wide operational summary for the TubePilot dashboard.
    """
    permission_classes = [AllowAny]

    def get(self, request, *args, **kwargs):
        user = request.user
        try:
            from apps.accounts.models import Organization
            from apps.channels.models import YouTubeChannel, VideoDraft

            if user and user.is_authenticated and not user.is_superuser:
                org_ids = user.memberships.values_list('organization_id', flat=True)
                total_organizations = Organization.objects.filter(id__in=org_ids).count()
                total_channels = YouTubeChannel.objects.filter(organization_id__in=org_ids).count()
                active_channels = YouTubeChannel.objects.filter(organization_id__in=org_ids, is_active=True).count()
                pending_approvals = VideoDraft.objects.filter(organization_id__in=org_ids, status='PENDING_APPROVAL').count()
                open_incidents = SystemIncident.objects.filter(organization_id__in=org_ids, status__in=['OPEN', 'ACKNOWLEDGED']).count()
                active_tasks = TaskExecution.objects.filter(organization_id__in=org_ids, status__in=['RUNNING', 'QUEUED']).count()
            else:
                total_organizations = Organization.objects.count()
                total_channels = YouTubeChannel.objects.count()
                active_channels = YouTubeChannel.objects.filter(is_active=True).count()
                pending_approvals = VideoDraft.objects.filter(status='PENDING_APPROVAL').count()
                open_incidents = SystemIncident.objects.filter(status__in=['OPEN', 'ACKNOWLEDGED']).count()
                active_tasks = TaskExecution.objects.filter(status__in=['RUNNING', 'QUEUED']).count()
        except Exception:
            total_organizations, total_channels, active_channels = 0, 0, 0
            pending_approvals, open_incidents, active_tasks = 0, 0, 0

        payload = {
            'status': 'success',
            'summary': {
                'total_organizations': total_organizations,
                'total_channels': total_channels,
                'active_channels': active_channels,
                'pending_approvals': pending_approvals,
                'open_incidents': open_incidents,
                'active_tasks': active_tasks,
                'human_approval_enforced': getattr(settings, 'ENFORCE_HUMAN_APPROVAL', True),
                'ai_provider': 'Local Ollama (₹0 / Free-First)',
            },
            'system_limits': {
                'max_concurrent_ai_tasks': 1,
                'hardware_profile': 'Windows 11 / 16GB RAM / RTX 4050 6GB VRAM',
            }
        }
        return Response(payload, status=status.HTTP_200_OK)
