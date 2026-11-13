import os
import subprocess
from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.exceptions import PermissionDenied, NotFound
from django.conf import settings

from .models import ResearchTopic, ContentIdea, ScriptVersion
from .serializers import (
    ResearchTopicSerializer,
    ContentIdeaSerializer,
    ScriptVersionSerializer,
    WorkflowTriggerSerializer
)
from apps.core.permissions import IsTenantMember
from apps.ai_engine.providers.factory import get_ai_provider
from apps.ai_engine.workflows.graph import run_full_pipeline

class ResearchTopicListCreateView(generics.ListCreateAPIView):
    """
    List research investigations for the caller's workspaces or create a new topic investigation.
    """
    serializer_class = ResearchTopicSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        user = self.request.user
        if user and user.is_authenticated:
            return ResearchTopic.objects.for_user(user)
        if getattr(settings, 'DEBUG', False):
            return ResearchTopic.objects.all().order_by('-created_at')
        return ResearchTopic.objects.none()

    def perform_create(self, serializer):
        user = self.request.user
        if user and user.is_authenticated:
            org = user.memberships.first().organization if user.memberships.exists() else None
        elif getattr(settings, 'DEBUG', False):
            from apps.accounts.models import Organization
            org = Organization.objects.first()
            if not org:
                org = Organization.objects.create(name="Default Studio")
        else:
            raise PermissionDenied("Authentication required.")
        serializer.save(organization=org)


class ResearchTopicDetailView(generics.RetrieveDestroyAPIView):
    serializer_class = ResearchTopicSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        user = self.request.user
        if user and user.is_authenticated:
            return ResearchTopic.objects.for_user(user)
        if getattr(settings, 'DEBUG', False):
            return ResearchTopic.objects.all().order_by('-created_at')
        return ResearchTopic.objects.none()


class ContentIdeaListView(generics.ListAPIView):
    serializer_class = ContentIdeaSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        user = self.request.user
        if user and user.is_authenticated:
            qs = ContentIdea.objects.for_user(user)
        elif getattr(settings, 'DEBUG', False):
            qs = ContentIdea.objects.all().order_by('-created_at')
        else:
            qs = ContentIdea.objects.none()
        topic_id = self.request.query_params.get('topic')
        if topic_id:
            qs = qs.filter(topic_id=topic_id)
        return qs


class ScriptVersionListView(generics.ListAPIView):
    serializer_class = ScriptVersionSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        user = self.request.user
        if user and user.is_authenticated:
            qs = ScriptVersion.objects.for_user(user)
        elif getattr(settings, 'DEBUG', False):
            qs = ScriptVersion.objects.all().order_by('-created_at')
        else:
            qs = ScriptVersion.objects.none()
        draft_id = self.request.query_params.get('draft')
        if draft_id:
            qs = qs.filter(draft_id=draft_id)
        return qs


class TriggerResearchWorkflowView(APIView):
    """
    Executes the 5-Agent LangGraph Research & Script Synthesis pipeline.
    Supports synchronous execution or dispatching to Celery async worker.
    """
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        serializer = WorkflowTriggerSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        user = request.user
        org_id = data.get('organization_id')
        if user and user.is_authenticated:
            if not org_id:
                membership = user.memberships.first()
                if not membership and not user.is_superuser:
                    raise PermissionDenied("No active organization found.")
                org_id = membership.organization.id if membership else None
            else:
                if not user.is_superuser and not user.memberships.filter(organization_id=org_id).exists():
                    raise PermissionDenied("Access to specified organization is unauthorized.")
        elif getattr(settings, 'DEBUG', False):
            from apps.accounts.models import Organization
            org = Organization.objects.first()
            if not org:
                org = Organization.objects.create(name="Default Studio")
            org_id = org.id
        else:
            raise PermissionDenied("Authentication required.")

        topic_title = data['topic']
        lang = data.get('language', 'en')
        is_async = data.get('async_execution', False)

        if is_async:
            from apps.core.tasks import execute_research_workflow_task
            topic_obj, _ = ResearchTopic.objects.get_or_create(
                organization_id=org_id,
                title=topic_title,
                defaults={'target_language': lang, 'status': 'PENDING'}
            )
            task = execute_research_workflow_task.delay(str(topic_obj.id), str(org_id))
            return Response({
                'status': 'queued',
                'message': 'Research pipeline submitted to background Celery queue.',
                'task_id': task.id,
                'topic_id': str(topic_obj.id)
            }, status=status.HTTP_202_ACCEPTED)

        # Synchronous execution
        result = run_full_pipeline(
            topic_title=topic_title,
            organization_id=str(org_id),
            language=lang
        )
        return Response({
            'status': 'completed',
            'pipeline_status': result.get('status'),
            'topic': topic_title,
            'ideas_count': len(result.get('content_ideas', [])),
            'script_generated': bool(result.get('script')),
            'tokens_consumed': result.get('tokens_consumed', 0),
            'step_history': result.get('step_history', []),
            'errors': result.get('errors', [])
        }, status=status.HTTP_200_OK)


class AIProviderStatusView(APIView):
    """
    Returns live operational status of Ollama, GPU memory, and configured models.
    """
    permission_classes = [AllowAny]

    def get(self, request, *args, **kwargs):
        provider = get_ai_provider()
        health = provider.health_check()

        # Check GPU status via nvidia-smi if available
        gpu_info = {'available': False, 'vram_total_mb': 0, 'vram_used_mb': 0}
        try:
            res = subprocess.run(
                ['nvidia-smi', '--query-gpu=name,memory.total,memory.used,utilization.gpu', '--format=csv,noheader,nounits'],
                capture_output=True, text=True, timeout=2
            )
            if res.returncode == 0:
                parts = [p.strip() for p in res.stdout.strip().split(',')]
                if len(parts) >= 3:
                    gpu_info = {
                        'available': True,
                        'name': parts[0],
                        'vram_total_mb': int(parts[1]),
                        'vram_used_mb': int(parts[2]),
                        'gpu_util_percent': int(parts[3]) if len(parts) > 3 else 0,
                    }
        except Exception:
            pass

        is_real_ai = health.get('is_real_ai', False)
        real_ai_available = health.get('target_model_ready', False) and health.get('status') == 'connected'

        return Response({
            'status': 'success',
            'is_real_ai': is_real_ai,
            'real_ai_available': real_ai_available,
            'provider': health,
            'gpu': gpu_info,
            'default_model': provider.model_name,
            'free_policy': {
                'cost_per_token': 0.0,
                'cloud_apis_used': False,
                'hardware_allocation': '6GB VRAM Consumer GPU'
            }
        }, status=status.HTTP_200_OK)


class AIPromptTestView(APIView):
    """
    Test direct prompt inference against the configured AI provider.
    """
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        prompt = request.data.get('prompt', '')
        if not prompt:
            return Response({'error': 'Prompt is required.'}, status=status.HTTP_400_BAD_REQUEST)
        provider = get_ai_provider()
        res = provider.generate_text(prompt=prompt, system_prompt="You are TubePilot AI assistant.")
        is_real_ai = getattr(res, 'is_real_ai', False) if hasattr(res, 'is_real_ai') else (provider.health_check().get('is_real_ai', False))
        return Response({
            'response': res.text,
            'latency_ms': res.latency_ms,
            'model': res.model_name,
            'tokens_used': res.tokens_used,
            'is_real_ai': is_real_ai,
            'provider_name': provider.__class__.__name__
        }, status=status.HTTP_200_OK)
