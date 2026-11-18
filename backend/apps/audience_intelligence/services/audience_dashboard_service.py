import logging
from typing import Dict, Any
from django.utils import timezone
from datetime import timedelta
from apps.channels.models import YouTubeChannel
from apps.community_manager.models import CommunityComment, ReplyDraft
from apps.audience_intelligence.models import AudienceInsight, AudienceQuestion, ContentDemandSignal

logger = logging.getLogger(__name__)

class AudienceDashboardService:
    """
    Assembles comprehensive audience intelligence analytics for frontend dashboards.
    """

    def get_dashboard_summary(self, channel: YouTubeChannel, days: int = 28) -> Dict[str, Any]:
        cutoff = timezone.now() - timedelta(days=days)

        # 1. Latest Sentiment snapshot
        latest_insight = AudienceInsight.objects.filter(
            channel=channel,
            organization=channel.organization
        ).first()

        sentiment_data = {
            'sample_size': latest_insight.sample_size if latest_insight else 0,
            'timeframe_days': days,
            'positive_pct': latest_insight.positive_percentage if latest_insight else 0.0,
            'negative_pct': latest_insight.negative_percentage if latest_insight else 0.0,
            'neutral_pct': latest_insight.neutral_percentage if latest_insight else 100.0,
            'common_concerns': latest_insight.common_concerns if latest_insight else [],
            'popular_requests': latest_insight.popular_requests if latest_insight else [],
            'audience_interests': latest_insight.audience_interests if latest_insight else []
        }

        # 2. Total comments & Reply Rate calculation
        total_comments = CommunityComment.objects.filter(
            channel=channel,
            organization=channel.organization,
            published_at__gte=cutoff
        ).count()

        replied_count = CommunityComment.objects.filter(
            channel=channel,
            organization=channel.organization,
            published_at__gte=cutoff,
            replies__status='POSTED'
        ).distinct().count()

        reply_rate = round((replied_count / total_comments * 100), 1) if total_comments > 0 else 0.0

        # 3. Top FAQs
        faqs = AudienceQuestion.objects.filter(
            channel=channel,
            organization=channel.organization
        )[:5]
        faq_data = [
            {
                'id': str(f.id),
                'question': f.question_text,
                'frequency': f.frequency,
                'suggested_answer': f.suggested_answer,
                'confidence': f.confidence,
                'status': f.status
            }
            for f in faqs
        ]

        # 4. Content Demand Signals
        signals = ContentDemandSignal.objects.filter(
            channel=channel,
            organization=channel.organization
        )[:5]
        demand_data = [
            {
                'id': str(s.id),
                'topic': s.requested_topic,
                'mentions': s.mention_count,
                'score': s.demand_score,
                'format': s.suggested_format,
                'problem': s.problem_statement,
                'is_converted': bool(s.converted_to_topic)
            }
            for s in signals
        ]

        return {
            'channel_id': str(channel.id),
            'channel_title': channel.title,
            'timeframe_days': days,
            'total_comments': total_comments,
            'replied_comments': replied_count,
            'reply_rate_percentage': reply_rate,
            'sentiment': sentiment_data,
            'top_faqs': faq_data,
            'demand_signals': demand_data
        }

