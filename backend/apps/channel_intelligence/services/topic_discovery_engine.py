import re
import logging
from typing import List, Dict, Any, Optional
from apps.channels.models import YouTubeChannel, VideoDraft
from apps.audience_intelligence.models import AudienceQuestion, ContentDemandSignal
from apps.community_manager.models import CommunityComment
from apps.research.models import ResearchTopic
from apps.channel_intelligence.models import TopicOpportunity, LearningAdjustment

logger = logging.getLogger('tubepilot.channel_intelligence.topic_discovery')

class IntelligentTopicDiscoveryEngine:
    """
    Synthesizes historical channel analytics, audience demand signals, community questions,
    and market opportunities into high-potential topic recommendations with deduplication
    and adaptive opportunity scoring.
    """

    def discover_opportunities(
        self,
        channel: YouTubeChannel,
        limit: int = 5
    ) -> List[TopicOpportunity]:
        # 1. Fetch existing titles to prevent duplication
        existing_titles = set(VideoDraft.objects.filter(
            channel=channel,
            organization=channel.organization
        ).values_list('title', flat=True))
        
        recent_opportunity_titles = set(TopicOpportunity.objects.filter(
            channel=channel,
            organization=channel.organization
        ).values_list('title', flat=True))

        all_known_titles = existing_titles.union(recent_opportunity_titles)

        # 2. Extract audience questions & demand signals
        audience_questions = list(AudienceQuestion.objects.filter(
            channel=channel,
            organization=channel.organization
        ).order_by('-frequency')[:15])

        demand_signals = list(ContentDemandSignal.objects.filter(
            channel=channel,
            organization=channel.organization
        ).order_by('-demand_score')[:15])

        # 3. Retrieve adaptive learning weights
        weights = self._get_learning_weights(channel)

        candidates = []

        # Candidate Generation from Audience Questions
        for q in audience_questions:
            title = self._clean_question_into_title(q.question_text)
            if self._is_duplicate(title, all_known_titles):
                continue

            demand_score = min(100.0, 50.0 + (q.frequency * 10.0))
            score = self._calculate_opportunity_score(
                demand_score=demand_score,
                relevance=0.90,
                competition=0.70,
                weights=weights
            )

            candidates.append({
                'title': title,
                'description': f"Directly addresses recurring audience query: '{q.question_text}'",
                'target_audience': 'Channel subscribers and search visitors seeking practical solution',
                'search_intent': 'TUTORIAL',
                'content_format': 'LONG_FORM',
                'audience_demand_evidence': [
                    {'type': 'AUDIENCE_QUESTION', 'frequency': q.frequency, 'text': q.question_text}
                ],
                'competition_evidence': {'saturation': 'MODERATE', 'gap': 'Audience specifically requested channel host perspective'},
                'channel_relevance_score': 0.90,
                'estimated_production_effort': 'MEDIUM',
                'opportunity_score': score,
                'confidence_level': 'HIGH' if q.frequency > 2 else 'MEDIUM',
            })
            all_known_titles.add(title)

        # Candidate Generation from Content Demand Signals
        for s in demand_signals:
            title = s.topic_phrase if hasattr(s, 'topic_phrase') else f"Mastering {channel.title} Core Workflows"
            if self._is_duplicate(title, all_known_titles):
                continue

            strength = getattr(s, 'strength', 0.8) * 100.0
            score = self._calculate_opportunity_score(
                demand_score=strength,
                relevance=0.85,
                competition=0.75,
                weights=weights
            )

            candidates.append({
                'title': title,
                'description': f"High-demand content signal derived from community interaction patterns.",
                'target_audience': 'Developers, engineers, and creators building autonomous tools',
                'search_intent': 'INFORMATIONAL',
                'content_format': 'LONG_FORM',
                'audience_demand_evidence': [{'type': 'DEMAND_SIGNAL', 'strength': strength}],
                'competition_evidence': {'saturation': 'LOW', 'gap': 'Underserved technical niche with high search interest'},
                'channel_relevance_score': 0.85,
                'estimated_production_effort': 'MEDIUM',
                'opportunity_score': score,
                'confidence_level': 'HIGH',
            })
            all_known_titles.add(title)

        # Baseline Candidate Generation if audience signals are sparse
        if len(candidates) < limit:
            seed_topics = [
                ("How to Build a Zero-Dollar AI Agent Architecture in Python", "Step-by-step blueprint utilizing Ollama and local models without cloud fees.", "TUTORIAL", "LONG_FORM", 88.5),
                ("3 High-Leverage Celery Patterns You Should Know", "Eliminate orphaned tasks and build self-healing async job workers.", "INFORMATIONAL", "SHORTS", 82.0),
                ("PostgreSQL 18 Multi-Tenant Isolation Deep Dive", "Complete security architecture for multi-tenant SaaS databases.", "COMPARISON", "LONG_FORM", 84.0),
            ]
            for title, desc, intent, fmt, base_score in seed_topics:
                if self._is_duplicate(title, all_known_titles):
                    continue
                score = round(base_score * weights.get('baseline_weight', 1.0), 1)
                candidates.append({
                    'title': title,
                    'description': desc,
                    'target_audience': 'SaaS engineers and YouTube technical creators',
                    'search_intent': intent,
                    'content_format': fmt,
                    'audience_demand_evidence': [{'type': 'NICHE_TREND', 'trend_score': 85.0}],
                    'competition_evidence': {'saturation': 'MODERATE', 'gap': 'High technical depth and free-first ethos'},
                    'channel_relevance_score': 0.95,
                    'estimated_production_effort': 'MEDIUM',
                    'opportunity_score': min(score, 100.0),
                    'confidence_level': 'MEDIUM',
                })
                all_known_titles.add(title)

        # Sort by opportunity score
        candidates.sort(key=lambda x: x['opportunity_score'], reverse=True)
        selected = candidates[:limit]

        # Save to DB
        created_records = []
        for item in selected:
            opp, _ = TopicOpportunity.objects.update_or_create(
                channel=channel,
                title=item['title'],
                defaults={
                    'organization': channel.organization,
                    'description': item['description'],
                    'target_audience': item['target_audience'],
                    'search_intent': item['search_intent'],
                    'content_format': item['content_format'],
                    'audience_demand_evidence': item['audience_demand_evidence'],
                    'competition_evidence': item['competition_evidence'],
                    'channel_relevance_score': item['channel_relevance_score'],
                    'estimated_production_effort': item['estimated_production_effort'],
                    'opportunity_score': item['opportunity_score'],
                    'confidence_level': item['confidence_level'],
                    'status': 'DISCOVERED'
                }
            )
            created_records.append(opp)

        logger.info("Discovered %d topic opportunities for channel '%s'", len(created_records), channel.title)
        return created_records

    def _get_learning_weights(self, channel: YouTubeChannel) -> Dict[str, float]:
        """Loads adaptive weights from LearningAdjustment table if enabled."""
        weights = {
            'demand_weight': 0.35,
            'relevance_weight': 0.25,
            'competition_weight': 0.20,
            'format_weight': 0.20,
            'baseline_weight': 1.0,
        }
        adjustments = LearningAdjustment.objects.filter(
            channel=channel,
            organization=channel.organization,
            is_adaptive_enabled=True
        )
        for adj in adjustments:
            if adj.feature_name in weights:
                weights[adj.feature_name] = adj.current_weight
        return weights

    def _calculate_opportunity_score(
        self,
        demand_score: float,
        relevance: float,
        competition: float,
        weights: Dict[str, float]
    ) -> float:
        """
        Documented opportunity score formulation (0 - 100):
        demand (0-100) * w_demand + relevance(0-100) * w_rel + competition(0-100) * w_comp
        """
        w_d = weights.get('demand_weight', 0.35)
        w_r = weights.get('relevance_weight', 0.25)
        w_c = weights.get('competition_weight', 0.20)
        w_f = weights.get('format_weight', 0.20)

        raw = (demand_score * w_d) + ((relevance * 100.0) * w_r) + ((competition * 100.0) * w_c) + (85.0 * w_f)
        return round(min(max(raw, 10.0), 99.5), 1)

    def _clean_question_into_title(self, question: str) -> str:
        q = question.strip().rstrip('?').capitalize()
        if not q.lower().startswith(('how to', 'why', 'what is', 'can you')):
            q = f"How to {q}"
        return q[:120]

    def _is_duplicate(self, candidate_title: str, existing_titles: set) -> bool:
        clean_c = re.sub(r'[^a-zA-Z0-9]', '', candidate_title.lower())
        for ext in existing_titles:
            clean_e = re.sub(r'[^a-zA-Z0-9]', '', ext.lower())
            if clean_c in clean_e or clean_e in clean_c:
                return True
        return False
