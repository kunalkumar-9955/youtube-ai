from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.shortcuts import get_object_or_404
from apps.core.utils import get_request_organization
from apps.channels.models import YouTubeChannel
from .models import AnalyticsSnapshot, AnalyticsMetric
from .serializers import (
    AnalyticsSnapshotSerializer,
    AnalyticsMetricSerializer,
    QueryAnalyticsInputSerializer
)
from .services.analytics_collector import YouTubeAnalyticsCollector
from .services.trends_calculator import AnalyticsTrendsCalculator
from .services.ai_analytics_assistant import AIAnalyticsAssistant

class AnalyticsStatusView(APIView):
    """
    Reports analytics service status, supported metrics, and data integrity guarantees.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({
            "status": "ready",
            "supported_ranges": ["7D", "28D", "90D", "CUSTOM"],
            "supported_metrics": [
                "views", "watch_time_minutes", "average_view_duration",
                "subscribers_net", "likes", "comments", "shares",
                "traffic_sources", "geography", "device_types"
            ],
            "ai_assistant": "Local LLM / Heuristic Evidence Synthesis",
            "free_first_guarantee": True,
            "quota_handling": "Respects official YouTube Analytics API daily quotas with offline caching"
        })


class AnalyticsDashboardView(APIView):
    """
    Returns unified channel performance dashboard with metrics, period trends, and graphs.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = QueryAnalyticsInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        org = get_request_organization(request)

        channel = get_object_or_404(YouTubeChannel, id=data['channel_id'], organization=org)

        collector = YouTubeAnalyticsCollector()
        snapshot = collector.collect_analytics(
            channel=channel,
            date_range_code=data.get('date_range', '28D'),
            start_date=data.get('start_date'),
            end_date=data.get('end_date')
        )

        trends_calc = AnalyticsTrendsCalculator()
        trends = trends_calc.compute_trends(snapshot)

        # Retrieve daily time series
        daily_metrics = AnalyticsMetric.objects.filter(
            channel=channel,
            organization=org,
            metric_date__gte=snapshot.start_date,
            metric_date__lte=snapshot.end_date
        ).order_by('metric_date')

        return Response({
            "snapshot": AnalyticsSnapshotSerializer(snapshot).data,
            "trends": trends,
            "daily_chart": AnalyticsMetricSerializer(daily_metrics, many=True).data
        }, status=status.HTTP_200_OK)


class AIAnalyticsInsightsView(APIView):
    """
    Invokes the AI Analytics Assistant to generate explainable, evidence-backed recommendations.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = QueryAnalyticsInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        org = get_request_organization(request)

        channel = get_object_or_404(YouTubeChannel, id=data['channel_id'], organization=org)

        collector = YouTubeAnalyticsCollector()
        snapshot = collector.collect_analytics(
            channel=channel,
            date_range_code=data.get('date_range', '28D'),
            start_date=data.get('start_date'),
            end_date=data.get('end_date')
        )

        trends_calc = AnalyticsTrendsCalculator()
        trends = trends_calc.compute_trends(snapshot)

        assistant = AIAnalyticsAssistant()
        insights = assistant.generate_insights(trends, channel.title)

        return Response(insights, status=status.HTTP_200_OK)
