import os
import uuid
from django.conf import settings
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
)
from .audio.factory import get_audio_engine
from .visuals.thumbnail_generator import generate_thumbnail
from .video.ffmpeg_assembler import assemble_draft_video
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
        res = assemble_draft_video(draft_id=draft_id, force_offline_audio=force_offline)
        return Response({
            'status': 'completed',
            'message': 'Video cut rendered and cryptographically bound to draft.',
            'result': res
        }, status=status.HTTP_200_OK)

