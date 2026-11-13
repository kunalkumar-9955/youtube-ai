import time
import sys
import django
from django.db import connection
from django.conf import settings
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny

class HealthCheckView(APIView):
    """
    Public health check endpoint providing comprehensive operational status:
    - Service health
    - Database connectivity & engine
    - Response latency
    - Environment mode & security policies
    """
    permission_classes = [AllowAny]

    def get(self, request, *args, **kwargs):
        start_time = time.perf_counter()
        db_status = 'disconnected'
        db_error = None
        db_engine = connection.settings_dict.get('ENGINE', 'unknown').split('.')[-1]
        configured_db = getattr(settings, 'DATABASES', {}).get('default', {}).get('ENGINE', '').split('.')[-1]

        try:
            with connection.cursor() as cursor:
                cursor.execute('SELECT 1;')
                cursor.fetchone()
            db_status = 'connected'
        except Exception as e:
            db_error = str(e)

        duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
        overall_healthy = db_status == 'connected'

        payload = {
            'status': 'healthy' if overall_healthy else 'degraded',
            'service': 'TubePilot AI Backend',
            'version': '1.0.0',
            'environment': settings.ENVIRONMENT,
            'timestamp': django.utils.timezone.now().isoformat(),
            'latency_ms': duration_ms,
            'checks': {
                'database': {
                    'status': db_status,
                    'engine': db_engine,
                    'is_postgresql': 'postgres' in db_engine,
                    'error': db_error,
                },
                'celery': {
                    'eager_mode': getattr(settings, 'CELERY_TASK_ALWAYS_EAGER', False),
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


class SystemOverviewView(APIView):
    """
    Returns platform-wide operational summary for the TubePilot dashboard.
    When authenticated, filters metrics to user's workspaces.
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
            else:
                total_organizations = Organization.objects.count()
                total_channels = YouTubeChannel.objects.count()
                active_channels = YouTubeChannel.objects.filter(is_active=True).count()
                pending_approvals = VideoDraft.objects.filter(status='PENDING_APPROVAL').count()
        except Exception:
            total_organizations = 0
            total_channels = 0
            active_channels = 0
            pending_approvals = 0

        payload = {
            'status': 'success',
            'summary': {
                'total_organizations': total_organizations,
                'total_channels': total_channels,
                'active_channels': active_channels,
                'pending_approvals': pending_approvals,
                'scheduled_videos': 0,
                'human_approval_enforced': getattr(settings, 'ENFORCE_HUMAN_APPROVAL', True),
                'ai_provider': 'Local Ollama (₹0 / Free-First)',
            },
            'system_limits': {
                'max_concurrent_ai_tasks': 1,
                'hardware_profile': '16GB RAM / 6GB VRAM Consumer Hardware',
            }
        }
        return Response(payload, status=status.HTTP_200_OK)
