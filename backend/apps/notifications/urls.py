from django.urls import path
from apps.notifications.views import (
    NotificationListView, UnreadNotificationCountView,
    MarkNotificationReadView, MarkAllNotificationsReadView
)

urlpatterns = [
    path('', NotificationListView.as_view(), name='notifications_list'),
    path('unread-count/', UnreadNotificationCountView.as_view(), name='notifications_unread_count'),
    path('mark-all-read/', MarkAllNotificationsReadView.as_view(), name='notifications_mark_all_read'),
    path('<uuid:pk>/read/', MarkNotificationReadView.as_view(), name='notification_mark_read'),
]

