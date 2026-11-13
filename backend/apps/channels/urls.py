from django.urls import path
from .views import (
    YouTubeChannelListCreateView,
    YouTubeChannelDetailView,
    VideoDraftListCreateView,
    VideoDraftDetailView,
    VideoDraftApproveView,
)

urlpatterns = [
    # Channels
    path('', YouTubeChannelListCreateView.as_view(), name='channel_list_create'),
    path('<uuid:pk>/', YouTubeChannelDetailView.as_view(), name='channel_detail'),

    # Video Content & Approvals
    path('videos/', VideoDraftListCreateView.as_view(), name='video_draft_list_create'),
    path('videos/<uuid:pk>/', VideoDraftDetailView.as_view(), name='video_draft_detail'),
    path('videos/<uuid:pk>/review/', VideoDraftApproveView.as_view(), name='video_draft_review'),
]
