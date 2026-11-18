from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.shortcuts import get_object_or_404
from apps.core.utils import get_request_organization
from apps.channels.models import YouTubeChannel
from apps.audience_intelligence.models import AudienceInsight, AudienceQuestion, ContentDemandSignal
from apps.audience_intelligence.serializers import (
    AudienceInsightSerializer, AudienceQuestionSerializer, ContentDemandSignalSerializer
)
from apps.audience_intelligence.services.sentiment_analyzer import AudienceSentimentAnalyzer
from apps.audience_intelligence.services.faq_clustering_service import FAQClusteringService
from apps.audience_intelligence.services.content_demand_service import ContentDemandService
from apps.audience_intelligence.services.audience_dashboard_service import AudienceDashboardService

class AudienceDashboardView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        org = get_request_organization(request)
        channel_id = request.query_params.get('channel_id')
        if not channel_id:
            first_chan = YouTubeChannel.objects.filter(organization=org).first()
            if not first_chan:
                return Response({'error': 'No YouTube channels configured'}, status=status.HTTP_404_NOT_FOUND)
            channel = first_chan
        else:
            channel = get_object_or_404(YouTubeChannel, id=channel_id, organization=org)

        days = int(request.query_params.get('days', 28))
        service = AudienceDashboardService()
        data = service.get_dashboard_summary(channel, days=days)
        return Response(data, status=status.HTTP_200_OK)


class RunAudienceAnalysisView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        org = get_request_organization(request)
        channel_id = request.data.get('channel_id')
        if not channel_id:
            return Response({'error': 'channel_id is required'}, status=status.HTTP_400_BAD_REQUEST)

        channel = get_object_or_404(YouTubeChannel, id=channel_id, organization=org)
        
        # 1. Sentiment analysis
        sentiment_analyzer = AudienceSentimentAnalyzer()
        insight = sentiment_analyzer.analyze_channel_sentiment(channel)

        # 2. FAQ clustering
        faq_service = FAQClusteringService()
        faqs = faq_service.cluster_channel_questions(channel)

        # 3. Demand signals
        demand_service = ContentDemandService()
        signals = demand_service.analyze_demand_signals(channel)

        return Response({
            'status': 'SUCCESS',
            'channel_id': str(channel.id),
            'sample_size': insight.sample_size,
            'faqs_identified': len(faqs),
            'demand_signals_extracted': len(signals)
        }, status=status.HTTP_200_OK)


class AudienceQuestionListView(generics.ListAPIView):
    serializer_class = AudienceQuestionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        org = get_request_organization(self.request)
        qs = AudienceQuestion.objects.filter(organization=org)
        channel_id = self.request.query_params.get('channel_id')
        if channel_id:
            qs = qs.filter(channel_id=channel_id)
        return qs


class ContentDemandSignalListView(generics.ListAPIView):
    serializer_class = ContentDemandSignalSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        org = get_request_organization(self.request)
        qs = ContentDemandSignal.objects.filter(organization=org)
        channel_id = self.request.query_params.get('channel_id')
        if channel_id:
            qs = qs.filter(channel_id=channel_id)
        return qs


class ConvertSignalToTopicView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, signal_id):
        org = get_request_organization(request)
        signal = get_object_or_404(ContentDemandSignal, id=signal_id, organization=org)
        service = ContentDemandService()
        topic = service.convert_signal_to_research_topic(signal.id, request.user)
        return Response({
            'status': 'SUCCESS',
            'signal_id': str(signal.id),
            'topic_id': str(topic.id),
            'topic_title': topic.title
        }, status=status.HTTP_201_CREATED)

