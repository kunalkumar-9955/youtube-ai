from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    ChannelManagerStatusView,
    OAuthInitView,
    OAuthCallbackView,
    OAuthDisconnectView,
    ChannelConfigViewSet,
    ChannelSyncView,
    ChannelSnapshotsView
)

router = DefaultRouter()
router.register(r'configs', ChannelConfigViewSet, basename='channel-configs')

urlpatterns = [
    path('status/', ChannelManagerStatusView.as_view(), name='channel-manager-status'),
    path('oauth/init/', OAuthInitView.as_view(), name='channel-oauth-init'),
    path('oauth/callback/', OAuthCallbackView.as_view(), name='channel-oauth-callback'),
    path('channels/<uuid:channel_id>/disconnect/', OAuthDisconnectView.as_view(), name='channel-oauth-disconnect'),
    path('channels/<uuid:channel_id>/sync/', ChannelSyncView.as_view(), name='channel-sync'),
    path('channels/<uuid:channel_id>/snapshots/', ChannelSnapshotsView.as_view(), name='channel-snapshots'),
    path('', include(router.urls)),
]

