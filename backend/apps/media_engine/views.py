import os
import uuid
from django.conf import settings
from django.http import FileResponse
from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated

from .models import MediaAsset
from .serializers import (
    MediaAssetSerializer,
    SynthesizeAudioRequestSerializer,
    GenerateThumbnailRequestSerializer,
    RenderVideoRequestSerializer,
    PreviewVisualsRequestSerializer,
    SceneVisualActionRequestSerializer,
)
from .audio.factory import get_audio_engine
from .visuals.thumbnail_generator import generate_thumbnail
from .video.ffmpeg_assembler import (
    assemble_draft_video,
    preview_draft_visuals,
    update_draft_scene_visual,
)
import imageio_ffmpeg

class MediaEngineStatusView(APIView):
    """
    Returns operational status of local media synthesis tools:
    - FFmpeg 9.0.2 binary location & version
    - EdgeTTS / Offline speech engine status
    - Available English & Hindi neural voices
    - Pillow image renderer status
    """
    permission_classes = [AllowAny]

    def get(self, request, *args, **kwargs):
        ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
        ffmpeg_ready = os.path.exists(ffmpeg_exe)

        audio_engine = get_audio_engine(language='en')
        voices = audio_engine.get_supported_voices()

        return Response({
            'status': 'healthy' if ffmpeg_ready else 'degraded',
            'ffmpeg': {
                'available': ffmpeg_ready,
                'binary_path': ffmpeg_exe,
                'version': '9.0.2',
            },
            'audio_engine': {
                'provider': 'EdgeTTS Neural (Zero-Cost Free API)',
                'languages_supported': ['en', 'hi'],
                'voices': voices,
            },
            'image_engine': {
                'provider': 'Pillow (PIL 12.3.0)',
                'themes': ['RED_CYBER', 'ELECTRIC_BLUE', 'SUNSET_AMBER', 'OBSIDIAN_TECH'],
            },
            'policies': {
                'free_policy': '100% Free / Zero API Subscriptions',
                'human_approval_enforced': True,
            }
        }, status=status.HTTP_200_OK)


class MediaAssetListView(generics.ListAPIView):
    serializer_class = MediaAssetSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        user = self.request.user
        if user and user.is_authenticated:
            qs = MediaAsset.objects.for_user(user)
        elif getattr(settings, 'DEBUG', False):
            qs = MediaAsset.objects.all().order_by('-created_at')
        else:
            qs = MediaAsset.objects.none()
        draft_id = self.request.query_params.get('draft')
        if draft_id:
            qs = qs.filter(draft_id=draft_id)
        asset_type = self.request.query_params.get('type')
        if asset_type:
            qs = qs.filter(asset_type=asset_type)
        return qs


class SynthesizeAudioView(APIView):
    """
    Synthesizes speech from text in English or Hindi using EdgeTTS or Offline Fallback.
    """
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        serializer = SynthesizeAudioRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        text = data['text']
        lang = data.get('language', 'en')
        voice = data.get('voice')
        force_offline = data.get('force_offline', False)

        engine = get_audio_engine(language=lang, force_offline=force_offline)
        output_filename = f"audio_{uuid.uuid4().hex[:10]}.mp3"
        output_dir = os.path.abspath(os.path.join(settings.BASE_DIR, '..', 'media', 'audio'))
        output_path = os.path.join(output_dir, output_filename)

        res = engine.synthesize(text=text, output_path=output_path, voice=voice)
        return Response(res, status=status.HTTP_200_OK)


class GenerateThumbnailView(APIView):
    """
    Generates high-contrast YouTube thumbnail (16:9 Long-form or 9:16 Shorts).
    """
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        serializer = GenerateThumbnailRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        title = data['title']
        fmt = data.get('format_type', 'LONG_FORM')
        theme = data.get('theme', 'RED_CYBER')
        badge = data.get('badge_label', 'AI GUIDE')
        channel = data.get('channel_name', 'TubePilot Studio')

        filename = f"thumb_{uuid.uuid4().hex[:10]}.png"
        output_dir = os.path.abspath(os.path.join(settings.BASE_DIR, '..', 'media', 'thumbnails'))
        output_path = os.path.join(output_dir, filename)

        res = generate_thumbnail(
            title=title,
            output_path=output_path,
            format_type=fmt,
            theme_name=theme,
            badge_label=badge,
            channel_name=channel
        )
        return Response(res, status=status.HTTP_200_OK)


class RenderVideoView(APIView):
    """
    Triggers end-to-end video synthesis for a VideoDraft:
    Audio voiceover + Visual storyboard cards + FFmpeg MP4 assembly + SHA-256 hash binding.
    """
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        serializer = RenderVideoRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        draft_id = str(data['draft_id'])
        is_async = data.get('async_execution', True)
        force_offline = data.get('force_offline_audio', False)

        from apps.channels.models import VideoDraft
        draft = VideoDraft.objects.filter(id=draft_id).first()
        if not draft:
            return Response({'error': 'VideoDraft not found.'}, status=status.HTTP_404_NOT_FOUND)

        if is_async:
            from apps.media_engine.tasks import render_video_draft_task
            task = render_video_draft_task.delay(draft_id, force_offline_audio=force_offline)
            return Response({
                'status': 'queued',
                'message': 'Video synthesis job submitted to background Celery queue.',
                'task_id': task.id,
                'draft_id': draft_id
            }, status=status.HTTP_202_ACCEPTED)

        # Synchronous execution
        force_offline_visuals = data.get('force_offline_visuals', False)
        res = assemble_draft_video(
            draft_id=draft_id,
            force_offline_audio=force_offline,
            force_offline_visuals=force_offline_visuals,
        )
        return Response({
            'status': 'completed',
            'message': 'Video cut rendered and cryptographically bound to draft.',
            'result': res
        }, status=status.HTTP_200_OK)


class PreviewDraftVisualsView(APIView):
    """
    Runs universal visual intelligence across all scenes of a draft, builds a contact sheet,
    and returns a structured visual quality report BEFORE final MP4 rendering.
    Supports both synchronous execution (HTTP 200) and long-running background task execution (HTTP 202 + polling).
    """
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        serializer = PreviewVisualsRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        draft_id = str(data['draft_id'])
        force_offline = data.get('force_offline_visuals', False)
        is_async = data.get('async_execution', False)

        from apps.channels.models import VideoDraft
        draft = VideoDraft.objects.filter(id=draft_id).first()
        if not draft:
            return Response({'error': f"Draft {draft_id} not found."}, status=status.HTTP_404_NOT_FOUND)

        if is_async:
            from datetime import timedelta
            from django.utils import timezone
            from apps.core.models import TaskExecution
            from apps.core.services.task_lifecycle import TaskLifecycleManager
            from apps.media_engine.tasks import preview_draft_visuals_task

            recent_active = TaskExecution.objects.filter(
                task_type='VISUAL_PREVIEW',
                status__in=['PENDING', 'QUEUED', 'RUNNING', 'RETRYING'],
                created_at__gte=timezone.now() - timedelta(minutes=10),
            ).order_by('-created_at')
            for active in recent_active:
                if (active.metadata or {}).get('draft_id') == draft_id:
                    return Response({
                        'status': active.status.lower(),
                        'duplicate_prevented': True,
                        'task_id': active.task_id,
                        'draft_id': draft_id,
                        'progress_percent': active.progress_percent,
                        'step': (active.metadata or {}).get('step', 'running'),
                    }, status=status.HTTP_202_ACCEPTED)

            task_id = str(uuid.uuid4())
            TaskLifecycleManager.register_task(
                task_id,
                'VISUAL_PREVIEW',
                organization_id=str(draft.organization.id),
                metadata={'draft_id': draft_id, 'step': 'queued'},
            )
            try:
                preview_draft_visuals_task.apply_async(
                    args=[draft_id],
                    kwargs={'force_offline_visuals': force_offline},
                    task_id=task_id,
                )
            except Exception as dispatch_err:
                TaskLifecycleManager.fail_task(task_id, dispatch_err, is_retryable=True, metadata={'step': 'dispatch_failed', 'draft_id': draft_id})
                return Response(
                    {'error': f'Failed to queue background visual preview task: {dispatch_err}'},
                    status=status.HTTP_503_SERVICE_UNAVAILABLE,
                )
            return Response({
                'status': 'queued',
                'task_id': task_id,
                'draft_id': draft_id,
                'progress_percent': 0,
                'step': 'queued',
            }, status=status.HTTP_202_ACCEPTED)

        try:
            res = preview_draft_visuals(
                draft_id=draft_id,
                force_offline_visuals=force_offline,
            )
            return Response(res, status=status.HTTP_200_OK)
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)


class PreviewVisualsTaskStatusView(APIView):
    """
    Polls execution status, per-scene progress, error details, and final preview payload
    for an asynchronous visual intelligence preview task.
    """
    permission_classes = [AllowAny]

    def get(self, request, task_id: str, *args, **kwargs):
        from apps.core.models import TaskExecution

        task = TaskExecution.objects.filter(task_id=task_id).first()
        if task:
            meta = task.metadata or {}
            payload = {
                'task_id': task.task_id,
                'status': task.status,
                'progress_percent': task.progress_percent,
                'step': meta.get('step', task.status.lower()),
                'draft_id': meta.get('draft_id'),
                'error': task.error_summary or None,
                'result': meta.get('preview_result') if task.status == 'COMPLETED' else None,
            }
            return Response(payload, status=status.HTTP_200_OK)

        # Fallback to Celery backend state if DB row was not yet visible
        try:
            from celery.result import AsyncResult
            async_res = AsyncResult(task_id)
            state = async_res.state
            if state == 'SUCCESS' and isinstance(async_res.result, dict):
                return Response({
                    'task_id': task_id,
                    'status': 'COMPLETED',
                    'progress_percent': 100,
                    'step': 'completed',
                    'result': async_res.result,
                    'error': None,
                }, status=status.HTTP_200_OK)
            if state == 'FAILURE':
                return Response({
                    'task_id': task_id,
                    'status': 'FAILED',
                    'progress_percent': 0,
                    'step': 'failed',
                    'error': str(async_res.result),
                    'result': None,
                }, status=status.HTTP_200_OK)
            if state in ('PENDING', 'STARTED', 'RETRY'):
                return Response({
                    'task_id': task_id,
                    'status': 'RUNNING' if state == 'STARTED' else 'QUEUED',
                    'progress_percent': 0,
                    'step': state.lower(),
                    'error': None,
                    'result': None,
                }, status=status.HTTP_200_OK)
        except Exception:
            pass

        return Response({'error': f"Preview task '{task_id}' not found."}, status=status.HTTP_404_NOT_FOUND)


class SceneVisualActionView(APIView):
    """
    Regenerates or replaces an individual scene image (by alternate candidate or custom query),
    or marks all selected scene visuals as accepted prior to video rendering.
    """
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        from apps.media_engine.services.visual_replacement_service import VisualOperationError

        serializer = SceneVisualActionRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            res = update_draft_scene_visual(
                draft_id=str(data['draft_id']),
                action=data['action'],
                scene_number=data.get('scene_number'),
                custom_query=data.get('custom_query'),
                force_offline_visuals=data.get('force_offline_visuals', False),
                idempotency_key=data.get('idempotency_key'),
                verified_subject=data.get('verified_subject'),
            )
            return Response(res, status=status.HTTP_200_OK)
        except VisualOperationError as op_err:
            return Response({
                'error': op_err.message,
                'error_code': op_err.code,
                'operation_id': op_err.operation_data.get('id'),
                'operation_status': op_err.operation_data.get('status'),
                'retry_count': op_err.operation_data.get('retry_count', 0),
                'recovery_actions': op_err.operation_data.get('recovery_actions', []),
                'manual_action_hint': op_err.operation_data.get('manual_action_hint', ''),
                'visual_operation': op_err.operation_data,
            }, status=op_err.http_status)
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)


class DraftVisualStateView(APIView):
    """
    Returns authoritative persisted scene visual mappings, self-heals stale/missing contact
    sheets if needed, and includes recent VisualOperation audit records for diagnostics.
    """
    permission_classes = [AllowAny]

    def get(self, request, *args, **kwargs):
        from apps.channels.models import VideoDraft
        from apps.media_engine.services.visual_replacement_service import get_authoritative_draft_visual_state

        draft_id = (request.query_params.get('draft_id') or '').strip()
        if not draft_id:
            return Response({'error': 'draft_id query parameter is required.'}, status=status.HTTP_400_BAD_REQUEST)

        user = request.user
        if user and user.is_authenticated:
            if not VideoDraft.objects.for_user(user).filter(id=draft_id).exists():
                return Response({'error': 'Draft not found in your organization.'}, status=status.HTTP_404_NOT_FOUND)
        elif not getattr(settings, 'DEBUG', False):
            return Response({'error': 'Authentication required.'}, status=status.HTTP_401_UNAUTHORIZED)

        try:
            state = get_authoritative_draft_visual_state(draft_id)
            return Response(state, status=status.HTTP_200_OK)
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_404_NOT_FOUND)


class VisualOperationListView(APIView):
    """Lists VisualOperation audit records for a draft within the user's organization."""
    permission_classes = [AllowAny]

    def get(self, request, *args, **kwargs):
        from apps.media_engine.models import VisualOperation
        from apps.media_engine.services.visual_replacement_service import serialize_visual_operation

        user = request.user
        if user and user.is_authenticated:
            qs = VisualOperation.objects.for_user(user)
        elif getattr(settings, 'DEBUG', False):
            qs = VisualOperation.objects.all()
        else:
            qs = VisualOperation.objects.none()

        draft_id = (request.query_params.get('draft') or request.query_params.get('draft_id') or '').strip()
        if draft_id:
            qs = qs.filter(draft_id=draft_id)

        ops = [serialize_visual_operation(op) for op in qs.order_by('-created_at')[:30]]
        return Response(ops, status=status.HTTP_200_OK)


class MediaPreviewFileView(APIView):
    """
    Safely serves generated local preview images (contact sheets, scene frames) restricted strictly
    inside the workspace media directory (prevents path traversal).
    """
    permission_classes = [AllowAny]

    def get(self, request, *args, **kwargs):
        raw_path = request.query_params.get('path', '').strip()
        if not raw_path:
            return Response({'error': 'Missing file path.'}, status=status.HTTP_400_BAD_REQUEST)
        allowed_roots = [
            os.path.abspath(os.path.join(settings.BASE_DIR, '..', 'media')),
            os.path.abspath(os.path.join(settings.BASE_DIR, 'media')),
        ]
        resolved = os.path.abspath(raw_path)
        in_root = False
        for root in allowed_roots:
            try:
                if os.path.commonpath([root, resolved]) == root:
                    in_root = True
                    break
            except ValueError:
                continue
        if not in_root:
            return Response({'error': 'Access denied outside media directory.'}, status=status.HTTP_403_FORBIDDEN)
        if not os.path.isfile(resolved):
            return Response({'error': 'File not found.'}, status=status.HTTP_404_NOT_FOUND)
        resp = FileResponse(open(resolved, 'rb'), content_type='image/png' if resolved.lower().endswith('.png') else 'image/jpeg')
        resp['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
        resp['Pragma'] = 'no-cache'
        return resp

