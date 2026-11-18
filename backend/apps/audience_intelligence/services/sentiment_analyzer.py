import logging
from typing import Dict, Any, List
from django.utils import timezone
from datetime import timedelta
from apps.channels.models import YouTubeChannel
from apps.community_manager.models import CommunityComment
from apps.audience_intelligence.models import AudienceInsight

logger = logging.getLogger(__name__)

class AudienceSentimentAnalyzer:
    """
    Computes sentiment proportions, recurring concerns, and audience interests from actual comment data.
    Mandatory Disclosures: Discloses exact sample size and collection window.
    Never asserts that comments represent the entirety of the channel's viewership.
    """

    def analyze_channel_sentiment(
        self,
        channel: YouTubeChannel,
        timeframe_days: int = 28
    ) -> AudienceInsight:
        """
        Processes comments from the specified timeframe and generates an AudienceInsight snapshot.
        """
        cutoff_date = timezone.now() - timedelta(days=timeframe_days)
        comments_qs = CommunityComment.objects.filter(
            channel=channel,
            organization=channel.organization,
            published_at__gte=cutoff_date
        ).select_related('classification')

        sample_size = comments_qs.count()

        if sample_size == 0:
            logger.info("No comments found in %d days for channel %s; recording baseline insight", timeframe_days, channel.title)
            return AudienceInsight.objects.create(
                organization=channel.organization,
                channel=channel,
                sample_size=0,
                timeframe_days=timeframe_days,
                positive_percentage=0.0,
                negative_percentage=0.0,
                neutral_percentage=100.0,
                common_concerns=["Insufficient comment data in specified period."],
                popular_requests=[],
                audience_interests=[]
            )

        pos_count = 0
        neg_count = 0
        neu_count = 0
        concerns: List[str] = []
        requests: List[str] = []
        interests: List[str] = []

        for comm in comments_qs:
            clf = getattr(comm, 'classification', None)
            cat = clf.category if clf else 'NEUTRAL'

            if cat in ['POSITIVE', 'APPRECIATION']:
                pos_count += 1
            elif cat in ['NEGATIVE', 'COMPLAINT', 'POTENTIALLY_HARMFUL']:
                neg_count += 1
                if clf and clf.explanation:
                    concerns.append(clf.explanation)
            else:
                neu_count += 1

            if cat == 'SUGGESTION':
                requests.append(comm.text[:80])

            # Extract basic interest keywords from text
            lower = comm.text.lower()
            for kw in ['docker', 'kubernetes', 'django', 'python', 'nextjs', 'react', 'security', 'devops', 'ai', 'aws', 'postgres']:
                if kw in lower and kw.title() not in interests:
                    interests.append(kw.title())

        pos_pct = round((pos_count / sample_size) * 100, 1)
        neg_pct = round((neg_count / sample_size) * 100, 1)
        neu_pct = round((neu_count / sample_size) * 100, 1)

        insight = AudienceInsight.objects.create(
            organization=channel.organization,
            channel=channel,
            sample_size=sample_size,
            timeframe_days=timeframe_days,
            positive_percentage=pos_pct,
            negative_percentage=neg_pct,
            neutral_percentage=neu_pct,
            common_concerns=concerns[:5],
            popular_requests=requests[:5],
            audience_interests=interests[:8]
        )
        return insight

