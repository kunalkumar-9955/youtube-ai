from django.urls import path
from .views import YouTubeChannelListCreateView, YouTubeChannelDetailView

urlpatterns = [
    path('', YouTubeChannelListCreateView.as_view(), name='channel_list_create'),
    path('<uuid:pk>/', YouTubeChannelDetailView.as_view(), name='channel_detail'),
]
