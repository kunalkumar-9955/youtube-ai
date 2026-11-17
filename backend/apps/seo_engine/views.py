from rest_framework import viewsets, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.conf import settings
from apps.core.utils import get_request_organization
from apps.channels.models import VideoDraft, YouTubeChannel
from .models import SEOAnalysis, CompetitorAnalysis
from .serializers import (
    SEOAnalysisSerializer,
    CompetitorAnalysisSerializer,
    GenerateSEOPackageInputSerializer,
    CompetitorSearchInputSerializer
)
from .services.seo_orchestrator import SEOOrchestrator
from .services.competitor_service import CompetitorResearchService

class SEOAnalysisViewSet(viewsets.ModelViewSet):
    """
    CRUD and Generation endpoints for SEO Intelligence.
    Tenant-isolated by organization.
    """
    permission_classes = [IsAuthenticated]
    serializer_class = SEOAnalysisSerializer

    def get_queryset(self):
        org = get_request_organization(self.request)
        if not org:
            return SEOAnalysis.objects.none()
        return SEOAnalysis.objects.filter(organization=org)

    def create(self, request, *args, **kwargs):
        serializer = GenerateSEOPackageInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        org = get_request_organization(request)

        draft = None
        if data.get('draft_id'):
            draft = VideoDraft.objects.filter(id=data['draft_id'], organization=org).first()

        orchestrator = SEOOrchestrator()
        result = orchestrator.generate_full_seo_package(
            topic=data['topic'],
            script_summary=data.get('script_summary', ''),
            language=data.get('language', 'en'),
            video_format=data.get('video_format', 'LONG_FORM'),
            channel_name=data.get('channel_name', 'TubePilot AI Channel'),
            category=data.get('category', 'Technology'),
            organization=org,
            draft=draft
        )

        return Response(result, status=status.HTTP_201_CREATED)


class CompetitorResearchView(APIView):
    """
    Analyzes public YouTube video metadata for competitor insights.
    Strictly isolated and clearly identified as public data.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = CompetitorSearchInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        url_or_id = serializer.validated_data['url_or_id']

        org = get_request_organization(request)

        channel = None
        if serializer.validated_data.get('channel_id'):
            channel = YouTubeChannel.objects.filter(id=serializer.validated_data['channel_id'], organization=org).first()

        service = CompetitorResearchService()
        meta = service.fetch_public_metadata(url_or_id)

        # Persist benchmark record
        record = CompetitorAnalysis.objects.create(
            organization=org,
            channel=channel,
            competitor_channel_id=meta['channel_id'],
            competitor_channel_name=meta['channel_title'],
            video_url=meta['video_url'],
            video_id=meta['video_id'],
            video_title=meta['title'],
            video_description=meta['description'],
            view_count=meta['view_count'],
            category=meta['category'],
            insights=meta['insights'],
            data_origin=meta['data_origin']
        )

        return Response(CompetitorAnalysisSerializer(record).data, status=status.HTTP_200_OK)


class SEOEngineStatusView(APIView):
    """
    Reports SEO engine operational health, supported languages, formats, and API status.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        has_yt_key = bool(getattr(settings, 'YOUTUBE_API_KEY', None))
        return Response({
            "status": "ready",
            "supported_languages": ["en", "hi", "hinglish"],
            "supported_formats": ["LONG_FORM", "SHORTS"],
            "scoring_engine": "transparent_100_point_scale",
            "youtube_api_status": "CONFIGURED" if has_yt_key else "OFFLINE_FALLBACK",
            "free_first_guarantee": True,
            "prohibited_actions": [
                "No ranking promises",
                "No private competitor analytics access",
                "No keyword stuffing"
            ]
        })
