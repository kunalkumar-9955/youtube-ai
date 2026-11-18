from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.utils import timezone
from django.shortcuts import get_object_or_404
from apps.core.utils import get_request_organization
from apps.notifications.models import UserNotification
from apps.notifications.serializers import UserNotificationSerializer

class NotificationListView(generics.ListAPIView):
    serializer_class = UserNotificationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        org = get_request_organization(self.request)
        qs = UserNotification.objects.filter(organization=org).select_related('channel')

        category = self.request.query_params.get('category')
        if category:
            qs = qs.filter(category=category)

        unread_only = self.request.query_params.get('unread')
        if unread_only == 'true':
            qs = qs.filter(is_read=False)

        priority = self.request.query_params.get('priority')
        if priority:
            qs = qs.filter(priority=priority)

        return qs[:50]


class UnreadNotificationCountView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        org = get_request_organization(request)
        count = UserNotification.objects.filter(organization=org, is_read=False).count()
        return Response({'unread_count': count}, status=status.HTTP_200_OK)


class MarkNotificationReadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        org = get_request_organization(request)
        notif = get_object_or_404(UserNotification, id=pk, organization=org)
        notif.is_read = True
        notif.read_at = timezone.now()
        notif.save(update_fields=['is_read', 'read_at'])
        return Response(UserNotificationSerializer(notif).data, status=status.HTTP_200_OK)


class MarkAllNotificationsReadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        org = get_request_organization(request)
        now = timezone.now()
        updated = UserNotification.objects.filter(organization=org, is_read=False).update(
            is_read=True,
            read_at=now
        )
        return Response({'marked_read_count': updated}, status=status.HTTP_200_OK)

