import os
import logging
from typing import Optional, List, Dict, Any
from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.exceptions import PermissionDenied, NotFound, ValidationError

from apps.core.utils import get_request_organization
from apps.channels.models import YouTubeChannel, VideoDraft
from .models import (
    ChannelIntelligenceReport,
    ContentPerformanceAnalysis,
    TopicOpportunity,
    StrategyRecommendation,
    OptimizationExperiment,
    ExperimentVariant,
    RecommendationOutcome,
    LearningAdjustment
)
from .serializers import (
    ChannelIntelligenceReportSerializer,
    ContentPerformanceAnalysisSerializer,
    TopicOpportunitySerializer,
    StrategyRecommendationSerializer,
    OptimizationExperimentSerializer,
    RecommendationOutcomeSerializer,
    LearningAdjustmentSerializer
)
from .services.channel_analyzer import ChannelIntelligenceEngine
from .services.content_evaluator import ContentPerformanceIntelligence
from .services.topic_discovery_engine import IntelligentTopicDiscoveryEngine
from .services.strategy_optimizer import StrategyOptimizationEngine
from .services.title_thumbnail_evaluator import TitleThumbnailIntelligenceEngine
from .services.publishing_time_analyzer import PublishingTimeIntelligence
from .services.learning_engine import AutonomousLearningEngine
from .services.multichannel_analyzer import MultiChannelIntelligenceEngine

logger = logging.getLogger('tubepilot.channel_intelligence.views')


def _resolve_channel(request, channel_id: Optional[str] = None) -> YouTubeChannel:
    org = get_request_organization(request, required=True)
    if channel_id:
        channel = YouTubeChannel.objects.filter(id=channel_id, organization=org).first()
        if not channel:
            raise NotFound(f"Channel '{channel_id}' not found in organization '{org.name}'.")
        return channel

    # Resolve from query params
    param_id = request.query_params.get('channel_id') or request.query_params.get('channel')
    if param_id:
        channel = YouTubeChannel.objects.filter(id=param_id, organization=org).first()
        if not channel:
            raise NotFound(f"Channel '{param_id}' not found in organization '{org.name}'.")
        return channel

    # Default to first channel
    channel = YouTubeChannel.objects.filter(organization=org, is_active=True).first()
    if not channel:
        channel = YouTubeChannel.objects.filter(organization=org).first()
    if not channel:
        raise NotFound(f"No channels found under organization '{org.name}'.")
    return channel


class ChannelIntelligenceReportView(APIView):
    """
    Retrieves or generates the latest Channel Intelligence Report.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        channel = _resolve_channel(request)
        days = int(request.query_params.get('days', 28))
        report = ChannelIntelligenceReport.objects.filter(
            channel=channel,
            organization=channel.organization,
            reporting_period_days=days
        ).order_by('-end_date').first()

        if not report:
            engine = ChannelIntelligenceEngine()
            report = engine.generate_report(channel, reporting_period_days=days)

        return Response(ChannelIntelligenceReportSerializer(report).data)

    def post(self, request, *args, **kwargs):
        channel = _resolve_channel(request)
        days = int(request.data.get('days', 28))
        engine = ChannelIntelligenceEngine()
        report = engine.generate_report(channel, reporting_period_days=days)
        return Response(ChannelIntelligenceReportSerializer(report).data, status=status.HTTP_201_CREATED)


class ContentPerformanceAnalysisListView(generics.ListAPIView):
    """
    Lists evaluated video performance analyses with retention findings and insights.
    """
    serializer_class = ContentPerformanceAnalysisSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        channel = _resolve_channel(self.request)
        qs = ContentPerformanceAnalysis.objects.filter(
            channel=channel,
            organization=channel.organization
        ).order_by('-created_at')

        # Auto-bootstrap sample analysis if empty
        if not qs.exists():
            evaluator = ContentPerformanceIntelligence()
            evaluator.analyze_video(channel, title=f"{channel.title} Core Tutorial Benchmark")
            qs = ContentPerformanceAnalysis.objects.filter(channel=channel)

        return qs[:50]


class TopicOpportunityListView(APIView):
    """
    Lists discovered topic opportunities or triggers fresh evidence-based discovery.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        channel = _resolve_channel(request)
        qs = TopicOpportunity.objects.filter(
            channel=channel,
            organization=channel.organization
        ).order_by('-opportunity_score')

        if not qs.exists():
            engine = IntelligentTopicDiscoveryEngine()
            qs = engine.discover_opportunities(channel, limit=5)

        return Response(TopicOpportunitySerializer(qs, many=True).data)

    def post(self, request, *args, **kwargs):
        channel = _resolve_channel(request)
        limit = int(request.data.get('limit', 5))
        engine = IntelligentTopicDiscoveryEngine()
        opportunities = engine.discover_opportunities(channel, limit=limit)
        return Response(TopicOpportunitySerializer(opportunities, many=True).data, status=status.HTTP_201_CREATED)


class TopicOpportunityConvertView(APIView):
    """
    Converts a discovered TopicOpportunity into an actionable VideoDraft in the content pipeline.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, pk, *args, **kwargs):
        channel = _resolve_channel(request)
        opportunity = TopicOpportunity.objects.filter(
            id=pk,
            channel=channel,
            organization=channel.organization
        ).first()

        if not opportunity:
            raise NotFound("Topic opportunity not found.")

        # Create VideoDraft
        draft = VideoDraft.objects.create(
            organization=channel.organization,
            channel=channel,
            title=opportunity.title,
            description=opportunity.description,
            status='DRAFT'
        )

        opportunity.status = 'CONVERTED_TO_DRAFT'
        opportunity.converted_draft = draft
        opportunity.save()

        # Link in closed-loop recommendation memory
        learning_engine = AutonomousLearningEngine()
        learning_engine.record_recommendation(
            channel=channel,
            recommendation_id=f"topic-opp-{opportunity.id}",
            recommendation_type='TOPIC_OPPORTUNITY',
            payload={'title': opportunity.title, 'score': opportunity.opportunity_score},
            supporting_evidence=opportunity.audience_demand_evidence,
            confidence=0.85
        )
        learning_engine.link_implemented_draft(f"topic-opp-{opportunity.id}", draft)

        return Response({
            'status': 'success',
            'opportunity_id': str(opportunity.id),
            'draft_id': str(draft.id),
            'draft_title': draft.title
        }, status=status.HTTP_201_CREATED)


class StrategyRecommendationListView(APIView):
    """
    Lists actionable strategy recommendations or triggers fresh strategic analysis.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        channel = _resolve_channel(request)
        qs = StrategyRecommendation.objects.filter(
            channel=channel,
            organization=channel.organization
        ).order_by('-created_at')

        if not qs.exists():
            optimizer = StrategyOptimizationEngine()
            qs = optimizer.generate_strategy_recommendations(channel)

        return Response(StrategyRecommendationSerializer(qs, many=True).data)

    def post(self, request, *args, **kwargs):
        channel = _resolve_channel(request)
        optimizer = StrategyOptimizationEngine()
        recommendations = optimizer.generate_strategy_recommendations(channel)
        return Response(StrategyRecommendationSerializer(recommendations, many=True).data, status=status.HTTP_201_CREATED)


class TitleAnalysisView(APIView):
    """
    Performs linguistic analysis, mobile length scoring, and generates 3 alternative titles.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        title = request.data.get('title', '').strip()
        if not title:
            raise ValidationError({'title': 'Title is required for analysis.'})

        engine = TitleThumbnailIntelligenceEngine()
        result = engine.analyze_title(title=title)
        return Response(result, status=status.HTTP_200_OK)


class ThumbnailAnalysisView(APIView):
    """
    Performs local image inspection on thumbnail: aspect ratio, contrast, luminance, mobile readability.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        image_path = request.data.get('image_path', '').strip()
        engine = TitleThumbnailIntelligenceEngine()
        result = engine.analyze_thumbnail_image(image_path=image_path)
        return Response(result, status=status.HTTP_200_OK)


class OptimizationExperimentListView(generics.ListCreateAPIView):
    """
    Lists or creates controlled variant experiments for titles, thumbnails, and schedules.
    """
    serializer_class = OptimizationExperimentSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        channel = _resolve_channel(self.request)
        return OptimizationExperiment.objects.filter(
            channel=channel,
            organization=channel.organization
        ).prefetch_related('variants').order_by('-created_at')

    def perform_create(self, serializer):
        channel = _resolve_channel(self.request)
        serializer.save(organization=channel.organization, channel=channel)


class OptimizationExperimentConcludeView(APIView):
    """
    Concludes an experiment, measures winner, and records learnings.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, pk, *args, **kwargs):
        channel = _resolve_channel(request)
        exp = OptimizationExperiment.objects.filter(
            id=pk,
            channel=channel,
            organization=channel.organization
        ).first()

        if not exp:
            raise NotFound("Optimization experiment not found.")

        engine = TitleThumbnailIntelligenceEngine()
        concluded = engine.conclude_experiment(str(exp.id))
        return Response(OptimizationExperimentSerializer(concluded).data)


class PublishingTimeAnalysisView(APIView):
    """
    Retrieves evidence-based publishing windows by day and hour with sample size disclosure.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        channel = _resolve_channel(request)
        engine = PublishingTimeIntelligence()
        result = engine.analyze_publishing_windows(channel)
        return Response(result, status=status.HTTP_200_OK)


class RecommendationOutcomeListView(generics.ListAPIView):
    """
    Lists closed-loop recommendation memory and outcome tracking records.
    """
    serializer_class = RecommendationOutcomeSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        channel = _resolve_channel(self.request)
        return RecommendationOutcome.objects.filter(
            channel=channel,
            organization=channel.organization
        ).order_by('-created_at')[:50]


class RecommendationDecisionView(APIView):
    """
    Records human decision (ACCEPTED, REJECTED, MODIFIED) on an AI recommendation.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, recommendation_id, *args, **kwargs):
        channel = _resolve_channel(request)
        decision = request.data.get('decision', 'ACCEPTED')
        notes = request.data.get('notes', '')

        learning_engine = AutonomousLearningEngine()
        rec = learning_engine.record_user_decision(recommendation_id, decision, notes)
        if not rec:
            raise NotFound(f"Recommendation '{recommendation_id}' not found.")

        return Response(RecommendationOutcomeSerializer(rec).data)


class RecommendationEvaluateView(APIView):
    """
    Triggers post-implementation outcome evaluation comparing observed lift against baseline.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, recommendation_id, *args, **kwargs):
        channel = _resolve_channel(request)
        metrics = request.data.get('metrics', None)

        learning_engine = AutonomousLearningEngine()
        outcome = learning_engine.evaluate_recommendation_outcome(recommendation_id, current_metrics=metrics)
        # Check if adaptive weights should be updated
        learning_engine.update_adaptive_weights(channel)

        return Response(RecommendationOutcomeSerializer(outcome).data)


class LearningAdjustmentsView(APIView):
    """
    Inspects or safely resets adaptive recommendation scoring weights.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        channel = _resolve_channel(request)
        adjustments = LearningAdjustment.objects.filter(
            channel=channel,
            organization=channel.organization
        )
        engine = AutonomousLearningEngine()
        current_weights = engine.get_current_weights(channel)
        return Response({
            'channel_id': str(channel.id),
            'current_weights': current_weights,
            'adjustments': LearningAdjustmentSerializer(adjustments, many=True).data
        })

    def post(self, request, *args, **kwargs):
        # Reset weights to default
        channel = _resolve_channel(request)
        engine = AutonomousLearningEngine()
        reset_weights = engine.reset_adaptive_weights(channel)
        return Response({
            'status': 'success',
            'detail': 'Adaptive weights reset to system defaults.',
            'weights': reset_weights
        })


class MultiChannelComparisonView(APIView):
    """
    Cross-channel comparative intelligence across portfolio channels normalized by audience reach.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        org = get_request_organization(request, required=True)
        engine = MultiChannelIntelligenceEngine()
        result = engine.compare_channels(org)
        return Response(result, status=status.HTTP_200_OK)
