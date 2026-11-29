from rest_framework import viewsets, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action
from django.shortcuts import get_object_or_404
from apps.core.utils import get_request_organization
from apps.core.permissions import IsTenantMember
from apps.channels.models import YouTubeChannel
from .models import YouTubeOAuthConnection, ChannelSnapshot, ChannelConfig
from .serializers import (
    YouTubeOAuthConnectionSerializer,
    ChannelSnapshotSerializer,
    ChannelConfigSerializer,
    OAuthInitInputSerializer,
    OAuthCallbackInputSerializer
)
from .services.oauth_service import YouTubeOAuthService
from .services.channel_sync_service import ChannelSyncService

class ChannelManagerStatusView(APIView):
    """
    Reports OAuth client configuration and channel management status.
    If Google OAuth credentials are not configured, accurately reports as BLOCKED.
    """
    permission_classes = [IsTenantMember]

    def get(self, request):
        is_oauth_ready = YouTubeOAuthService.is_configured()
        return Response({
            "status": "ready" if is_oauth_ready else "BLOCKED",
            "oauth_configured": is_oauth_ready,
            "reason": None if is_oauth_ready else "Missing GOOGLE_OAUTH_CLIENT_ID / GOOGLE_OAUTH_CLIENT_SECRET environment settings",
            "supported_scopes": [
                "youtube.readonly",
                "youtube.upload",
                "yt-analytics.readonly"
            ],
            "token_encryption": "AES-128-CBC with HMAC-SHA256 (Fernet)",
            "safety_policy": "Human approval strictly enforced before public upload"
        })


class OAuthInitView(APIView):
    """
    Initiates Google OAuth 2.0 authorization flow.
    Returns authorization URL and state nonce.
    """
    permission_classes = [IsTenantMember]

    def post(self, request):
        serializer = OAuthInitInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        org = get_request_organization(request)

        channel = get_object_or_404(YouTubeChannel, id=serializer.validated_data['channel_id'], organization=org)

        if not YouTubeOAuthService.is_configured():
            return Response({
                "status": "BLOCKED",
                "error": "Google OAuth is not configured on this instance.",
                "action_required": "Please set GOOGLE_OAUTH_CLIENT_ID and GOOGLE_OAUTH_CLIENT_SECRET in server environment."
            }, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        oauth_svc = YouTubeOAuthService()
        auth_url, state = oauth_svc.generate_authorization_url(
            channel=channel,
            redirect_uri=serializer.validated_data['redirect_uri']
        )
        return Response({
            "authorization_url": auth_url,
            "state": state
        }, status=status.HTTP_200_OK)


class OAuthCallbackView(APIView):
    """
    Handles OAuth callback code exchange and encrypts tokens at rest.
    """
    permission_classes = [IsTenantMember]

    def post(self, request):
        serializer = OAuthCallbackInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        oauth_svc = YouTubeOAuthService()
        try:
            connection = oauth_svc.exchange_code_for_tokens(
                code=data['code'],
                state=data['state'],
                redirect_uri=data['redirect_uri']
            )
            return Response(YouTubeOAuthConnectionSerializer(connection).data, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


class OAuthDisconnectView(APIView):
    """
    Disconnects a channel's OAuth link and clears encrypted credentials.
    """
    permission_classes = [IsTenantMember]

    def post(self, request, channel_id):
        org = get_request_organization(request)

        channel = get_object_or_404(YouTubeChannel, id=channel_id, organization=org)
        connection = getattr(channel, 'oauth_connection', None)
        if connection:
            connection.disconnect()
            channel.sync_status = 'DISCONNECTED'
            channel.save()
            return Response({"status": "disconnected", "channel_id": channel.channel_id})
        return Response({"status": "not_connected"}, status=status.HTTP_200_OK)


class ChannelConfigViewSet(viewsets.ModelViewSet):
    """
    Configures publishing preferences, default visibility, and metadata for a channel.
    """
    permission_classes = [IsAuthenticated]
    serializer_class = ChannelConfigSerializer

    def get_queryset(self):
        org = get_request_organization(self.request)
        if not org:
            return ChannelConfig.objects.none()
        return ChannelConfig.objects.filter(organization=org)

    def perform_create(self, serializer):
        org = get_request_organization(self.request)
        serializer.save(organization=org)


class ChannelSyncView(APIView):
    """
    Syncs live channel metrics and records daily snapshot.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, channel_id):
        org = get_request_organization(request)

        channel = get_object_or_404(YouTubeChannel, id=channel_id, organization=org)
        sync_svc = ChannelSyncService()
        result = sync_svc.sync_channel(channel)
        return Response(result, status=status.HTTP_200_OK)


class ChannelSnapshotsView(APIView):
    """
    Returns historical snapshots of channel growth.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, channel_id):
        org = get_request_organization(request)

        channel = get_object_or_404(YouTubeChannel, id=channel_id, organization=org)
        snapshots = ChannelSnapshot.objects.filter(channel=channel, organization=org).order_by('-snapshot_date')[:30]
        return Response(ChannelSnapshotSerializer(snapshots, many=True).data)
