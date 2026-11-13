from rest_framework import generics
from rest_framework.permissions import AllowAny
from .models import YouTubeChannel
from .serializers import YouTubeChannelSerializer

class YouTubeChannelListCreateView(generics.ListCreateAPIView):
    """
    List registered YouTube channels or register a new channel.
    """
    queryset = YouTubeChannel.objects.all()
    serializer_class = YouTubeChannelSerializer
    permission_classes = [AllowAny]

class YouTubeChannelDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    Retrieve, update or disconnect a YouTube channel.
    """
    queryset = YouTubeChannel.objects.all()
    serializer_class = YouTubeChannelSerializer
    permission_classes = [AllowAny]
