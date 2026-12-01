from django.conf import settings
from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny, SAFE_METHODS
from rest_framework.exceptions import PermissionDenied, NotFound
from .models import YouTubeChannel, VideoDraft
from .serializers import YouTubeChannelSerializer, VideoDraftSerializer
from apps.core.permissions import IsTenantMember, CanApproveContent
from apps.core.models import AuditLog

class YouTubeChannelListCreateView(generics.ListCreateAPIView):
    """
    List channels accessible to the authenticated user's organizations,
    or register a new channel under an authorized organization.
    """
    serializer_class = YouTubeChannelSerializer
    permission_classes = [AllowAny] if getattr(settings, 'DEBUG', False) else [IsAuthenticated, IsTenantMember]

    def get_queryset(self):
        return YouTubeChannel.objects.for_user(self.request.user)

    def perform_create(self, serializer):
        # Validation in serializer ensures the user belongs to serializer.validated_data['organization']
        instance = serializer.save()
        AuditLog.objects.create(
            action='CREATE',
            entity_type='YouTubeChannel',
            entity_id=str(instance.id),
            actor=self.request.user if self.request.user and self.request.user.is_authenticated else None,
            details={'title': instance.title, 'channel_id': instance.channel_id, 'org_id': str(instance.organization.id)}
        )


class YouTubeChannelDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    Retrieve, update or delete a channel scoped strictly to user's authorized workspaces.
    """
    serializer_class = YouTubeChannelSerializer
    permission_classes = [AllowAny] if getattr(settings, 'DEBUG', False) else [IsAuthenticated, IsTenantMember]

    def get_queryset(self):
        return YouTubeChannel.objects.for_user(self.request.user)

    def perform_destroy(self, instance):
        AuditLog.objects.create(
            action='DELETE',
            entity_type='YouTubeChannel',
            entity_id=str(instance.id),
            actor=self.request.user,
            details={'title': instance.title, 'channel_id': instance.channel_id}
        )
        instance.delete()


class VideoDraftListCreateView(generics.ListCreateAPIView):
    """
    List video drafts for the user's workspaces or create a new draft.
    In local DEBUG=True development mode, read-only GET matches ScriptVersionListView
    and YouTubeChannelListCreateView so Script Studio -> Video Production works smoothly
    while strictly preserving tenant filtering for authenticated users and auth on writes.
    """
    serializer_class = VideoDraftSerializer
    permission_classes = [IsAuthenticated, IsTenantMember]

    def get_permissions(self):
        if getattr(settings, 'DEBUG', False) and self.request.method in SAFE_METHODS:
            return [AllowAny()]
        return [IsAuthenticated(), IsTenantMember()]

    def get_queryset(self):
        qs = VideoDraft.objects.for_user(self.request.user).prefetch_related('script_versions')
        channel_id = self.request.query_params.get('channel')
        if channel_id:
            qs = qs.filter(channel_id=channel_id)
        return qs

    def perform_create(self, serializer):
        draft = serializer.save()
        AuditLog.objects.create(
            action='CREATE',
            entity_type='VideoDraft',
            entity_id=str(draft.id),
            actor=self.request.user,
            details={'title': draft.title, 'channel': draft.channel.title}
        )


class VideoDraftDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    Retrieve, modify, or delete a video draft.
    Any content modification to an already approved draft will automatically invalidate approval!
    """
    serializer_class = VideoDraftSerializer
    permission_classes = [IsAuthenticated, IsTenantMember]

    def get_permissions(self):
        if getattr(settings, 'DEBUG', False) and self.request.method in SAFE_METHODS:
            return [AllowAny()]
        return [IsAuthenticated(), IsTenantMember()]

    def get_queryset(self):
        return VideoDraft.objects.for_user(self.request.user).prefetch_related('script_versions')

    def perform_update(self, serializer):
        instance = serializer.instance
        was_approved = instance.status == 'APPROVED'
        updated = serializer.save()
        
        # Check if approval was invalidated due to content modification
        if was_approved and updated.status == 'DRAFT':
            AuditLog.objects.create(
                action='INVALIDATE',
                entity_type='VideoDraft',
                entity_id=str(updated.id),
                actor=self.request.user,
                details={'reason': 'Content modified after approval.'}
            )


class VideoDraftApproveView(APIView):
    """
    Dedicated Human-in-the-Loop Approval Gateway.
    Only authorized reviewers in the channel's organization can execute this action.
    """
    permission_classes = [IsAuthenticated, CanApproveContent]

    def post(self, request, pk, *args, **kwargs):
        draft = VideoDraft.objects.for_user(request.user).filter(pk=pk).first()
        if not draft:
            raise NotFound("Video draft not found in your authorized workspaces.")

        self.check_object_permissions(request, draft)

        action = request.data.get('action', 'approve').lower()
        if action == 'approve':
            draft.approve(request.user)
            AuditLog.objects.create(
                action='APPROVE',
                entity_type='VideoDraft',
                entity_id=str(draft.id),
                actor=request.user,
                details={'title': draft.title, 'content_hash': draft.content_hash}
            )
            return Response({
                'status': 'success',
                'message': 'Human approval granted successfully.',
                'draft': VideoDraftSerializer(draft, context={'request': request}).data
            }, status=status.HTTP_200_OK)
        elif action == 'reject':
            reason = request.data.get('reason', '')
            draft.reject(request.user, reason=reason)
            AuditLog.objects.create(
                action='REJECT',
                entity_type='VideoDraft',
                entity_id=str(draft.id),
                actor=request.user,
                details={'title': draft.title, 'reason': reason}
            )
            return Response({
                'status': 'success',
                'message': 'Draft rejected with feedback.',
                'draft': VideoDraftSerializer(draft, context={'request': request}).data
            }, status=status.HTTP_200_OK)
        else:
            return Response({
                'status': 'error',
                'detail': "Invalid action. Must be 'approve' or 'reject'."
            }, status=status.HTTP_400_BAD_REQUEST)
