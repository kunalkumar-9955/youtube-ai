import logging
from typing import List, Dict, Any, Optional
from apps.channels.models import YouTubeChannel
from apps.community_manager.models import CommunityComment
from apps.audience_intelligence.models import ContentDemandSignal
from apps.research.models import ResearchTopic

logger = logging.getLogger(__name__)

class ContentDemandService:
    """
    Extracts audience demand signals from comments and suggestions,
    scoring their viability and linking them to Phase 2 ResearchTopic discovery.
    """

    def analyze_demand_signals(self, channel: YouTubeChannel) -> List[ContentDemandSignal]:
        """
        Scans suggestions and questions to identify content gaps and new video opportunities.
        """
        suggestions_qs = CommunityComment.objects.filter(
            channel=channel,
            organization=channel.organization,
            classification__category__in=['SUGGESTION', 'QUESTION']
        )

        demand_map: Dict[str, Dict[str, Any]] = {}

        for comm in suggestions_qs:
            text = comm.text
            topic_name, fmt = self._extract_topic_and_format(text)
            if not topic_name:
                continue

            if topic_name not in demand_map:
                demand_map[topic_name] = {
                    'mentions': 1,
                    'format': fmt,
                    'problem': text
                }
            else:
                demand_map[topic_name]['mentions'] += 1

        saved_signals: List[ContentDemandSignal] = []
        for topic_name, info in demand_map.items():
            score = min(40.0 + (info['mentions'] * 15.0), 95.0)
            signal, _ = ContentDemandSignal.objects.update_or_create(
                channel=channel,
                organization=channel.organization,
                requested_topic=topic_name,
                defaults={
                    'mention_count': info['mentions'],
                    'demand_score': score,
                    'suggested_format': info['format'],
                    'problem_statement': info['problem'][:500]
                }
            )
            saved_signals.append(signal)

        return saved_signals

    def _extract_topic_and_format(self, text: str) -> tuple[Optional[str], str]:
        lower = text.lower()
        fmt = 'LONG_FORM'
        if any(w in lower for w in ['short', 'shorts', 'quick tip', 'in 60 seconds', '1 minute']):
            fmt = 'SHORTS'
        elif any(w in lower for w in ['course', 'series', 'playlist', 'part 2', 'from scratch']):
            fmt = 'SERIES'

        if 'docker' in lower and ('optimi' in lower or 'speed' in lower):
            return "Docker Container Image Optimization", fmt
        elif 'kubernetes' in lower or 'k8s' in lower:
            return "Kubernetes Cluster Architecture for Beginners", fmt
        elif 'redis' in lower or 'celery' in lower:
            return "Async Task Queue Architecture with Celery and Redis", fmt
        elif 'security' in lower or 'oauth' in lower:
            return "OAuth 2.0 and API Security Best Practices", fmt
        elif 'django' in lower and ('react' in lower or 'next' in lower):
            return "Full-Stack SaaS Architecture with Django and Next.js", fmt

        # Fallback to key phrase extraction if explicit suggestion
        if 'next video' in lower or 'tutorial on' in lower:
            clean = text.replace('please', '').replace('tutorial on', '').replace('next video', '').strip()
            if len(clean) > 8:
                return clean[:60].title(), fmt

        return None, fmt

    def convert_signal_to_research_topic(
        self,
        signal_id: str,
        user
    ) -> Optional[ResearchTopic]:
        """
        Promotes an audience demand signal directly into a ResearchTopic in apps.research.
        Does NOT automatically publish content; sets initial status for review.
        """
        signal = ContentDemandSignal.objects.get(id=signal_id)
        if signal.converted_to_topic:
            return signal.converted_to_topic

        # Create ResearchTopic in apps.research
        topic = ResearchTopic.objects.create(
            organization=signal.organization,
            title=signal.requested_topic,
            category="Audience Request",
            relevance_score=signal.demand_score,
            target_language='en',
            status='PENDING'
        )

        signal.converted_to_topic = topic
        signal.save(update_fields=['converted_to_topic'])
        logger.info("Demand signal %s promoted to ResearchTopic %s by %s", signal.id, topic.id, user.username)
        return topic
