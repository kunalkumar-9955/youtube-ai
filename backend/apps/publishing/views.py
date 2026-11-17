from rest_framework import viewsets, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action
from django.shortcuts import get_object_or_404
from apps.core.utils import get_request_organization
from apps.channels.models import VideoDraft, YouTubeChannel
from .models import PublishingSchedule, PublishingApproval, UploadSession, PublishingAuditLog
from .serializers import (
    PublishingScheduleSerializer,
    PublishingApprovalSerializer,
    UploadSessionSerializer,
    PublishingAuditLogSerializer,
    ApproveDraftInputSerializer,
    RejectDraftInputSerializer,
    ScheduleDraftInputSerializer,
    UploadDraftInputSerializer,
    KillSwitchInputSerializer
)
from .services.approval_gateway import HumanApprovalGateway
from .services.calendar_service import ContentCalendarService
from .services.upload_engine import YouTubeUploadEngine

class PublishingStatusView(APIView):
    """
    Reports publishing gateway status, mandatory approval enforcement, and kill switch status.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({
            "status": "ready",
            "human_approval_mandatory": True,
            "anti_autonomous_upload_policy": "AI strictly barred from independent public uploading",
            "emergency_kill_switch_available": True,
            "supported_visibilities": ["PRIVATE", "UNLISTED", "PUBLIC"],
            "default_visibility": "PRIVATE",
            "resumable_upload_supported": True,
            "sha256_binary_binding": True
        })


class HumanApprovalViewSet(viewsets.ModelViewSet):
    """
    Human sign-off, rejection, and emergency kill-switch gateway.
    Tenant-isolated by organization.
    """
    permission_classes = [IsAuthenticated]
    serializer_class = PublishingApprovalSerializer

    def get_queryset(self):
        org = get_request_organization(self.request)
        if not org:
            return PublishingApproval.objects.none()
        return PublishingApproval.objects.filter(organization=org).order_by('-created_at')

    @action(detail=False, methods=['post'], url_path='approve')
    def approve_video(self, request):
        serializer = ApproveDraftInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        org = get_request_organization(request)

        draft = get_object_or_404(VideoDraft, id=data['draft_id'], organization=org)

        gateway = HumanApprovalGateway()
        try:
            approval = gateway.grant_approval(
                draft=draft,
                user=request.user,
                script_version=data.get('script_version'),
                video_path=data.get('video_path'),
                is_public_authorized=data.get('is_public_authorized', False),
                notes=data.get('notes', '')
            )
            return Response(PublishingApprovalSerializer(approval).data, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['post'], url_path='reject')
    def reject_video(self, request):
        serializer = RejectDraftInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        org = get_request_organization(request)

        draft = get_object_or_404(VideoDraft, id=data['draft_id'], organization=org)
        gateway = HumanApprovalGateway()
        try:
            approval = gateway.reject_draft(
                draft=draft,
                user=request.user,
                reason=data.get('reason', '')
            )
            return Response(PublishingApprovalSerializer(approval).data, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['post'], url_path='kill-switch')
    def emergency_kill_switch(self, request):
        serializer = KillSwitchInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        org = get_request_organization(request)

        draft = get_object_or_404(VideoDraft, id=data['draft_id'], organization=org)
        gateway = HumanApprovalGateway()
        gateway.activate_emergency_kill_switch(draft, request.user, data.get('reason', 'Emergency stop'))

        return Response({
            "status": "EMERGENCY_KILL_SWITCH_TRIPPED",
            "draft_id": str(draft.id),
            "message": "All scheduled or active publishing operations permanently terminated."
        }, status=status.HTTP_200_OK)


class CalendarViewSet(viewsets.ModelViewSet):
    """
    Visual content calendar management and publication scheduling.
    """
    permission_classes = [IsAuthenticated]
    serializer_class = PublishingScheduleSerializer

    def get_queryset(self):
        org = get_request_organization(self.request)
        if not org:
            return PublishingSchedule.objects.none()
        return PublishingSchedule.objects.filter(organization=org).order_by('scheduled_time_utc')

    @action(detail=False, methods=['get'], url_path='month-view')
    def month_view(self, request):
        org = get_request_organization(request)

        year = int(request.query_params.get('year', 0)) or None
        month = int(request.query_params.get('month', 0)) or None
        user_tz = request.query_params.get('tz', 'UTC')

        cal_svc = ContentCalendarService()
        items = cal_svc.get_calendar_items(org, year=year, month=month, user_tz=user_tz)
        return Response(items, status=status.HTTP_200_OK)

    @action(detail=False, methods=['post'], url_path='schedule')
    def schedule_draft(self, request):
        serializer = ScheduleDraftInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        org = get_request_organization(request)

        draft = get_object_or_404(VideoDraft, id=data['draft_id'], organization=org)
        cal_svc = ContentCalendarService()
        try:
            schedule = cal_svc.schedule_draft(
                draft=draft,
                scheduled_time_utc=data['scheduled_time_utc'],
                visibility=data.get('visibility', 'PRIVATE'),
                user_tz=data.get('user_timezone', 'UTC'),
                user=request.user
            )
            return Response(PublishingScheduleSerializer(schedule).data, status=status.HTTP_201_CREATED)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


class UploadGatewayViewSet(viewsets.ModelViewSet):
    """
    Pre-flight upload verification and resumable YouTube upload execution.
    """
    permission_classes = [IsAuthenticated]
    serializer_class = UploadSessionSerializer

    def get_queryset(self):
        org = get_request_organization(self.request)
        if not org:
            return UploadSession.objects.none()
        return UploadSession.objects.filter(organization=org).order_by('-created_at')

    @action(detail=False, methods=['post'], url_path='pre-flight')
    def pre_flight_check(self, request):
        draft_id = request.data.get('draft_id')
        visibility = request.data.get('visibility', 'PRIVATE')

        org = get_request_organization(request)

        draft = get_object_or_404(VideoDraft, id=draft_id, organization=org)
        engine = YouTubeUploadEngine()
        result = engine.prepare_and_validate(draft, target_visibility=visibility)
        return Response(result, status=status.HTTP_200_OK if result.get('valid') else status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['post'], url_path='execute')
    def execute_upload(self, request):
        serializer = UploadDraftInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        org = get_request_organization(request)

        draft = get_object_or_404(VideoDraft, id=data['draft_id'], organization=org)
        engine = YouTubeUploadEngine()
        try:
            session = engine.execute_upload(
                draft=draft,
                target_visibility=data.get('visibility', 'PRIVATE'),
                thumbnail_path=data.get('thumbnail_path'),
                user=request.user
            )
            return Response(UploadSessionSerializer(session).data, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
