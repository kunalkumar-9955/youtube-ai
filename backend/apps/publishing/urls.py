from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    PublishingStatusView,
    HumanApprovalViewSet,
    CalendarViewSet,
    UploadGatewayViewSet
)

router = DefaultRouter()
router.register(r'approvals', HumanApprovalViewSet, basename='publishing-approvals')
router.register(r'calendar', CalendarViewSet, basename='publishing-calendar')
router.register(r'uploads', UploadGatewayViewSet, basename='publishing-uploads')

urlpatterns = [
    path('status/', PublishingStatusView.as_view(), name='publishing-status'),
    path('', include(router.urls)),
]

