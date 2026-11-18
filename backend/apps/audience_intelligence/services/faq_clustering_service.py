import re
import logging
from typing import List, Dict, Any
from apps.channels.models import YouTubeChannel
from apps.community_manager.models import CommunityComment
from apps.audience_intelligence.models import AudienceQuestion

logger = logging.getLogger(__name__)

class FAQClusteringService:
    """
    Groups recurring audience questions, detects frequency patterns, and prepares suggested answers.
    """

    def cluster_channel_questions(self, channel: YouTubeChannel) -> List[AudienceQuestion]:
        """
        Processes comments marked as questions and consolidates recurring patterns into AudienceQuestion entries.
        """
        questions_qs = CommunityComment.objects.filter(
            channel=channel,
            organization=channel.organization,
            classification__category='QUESTION'
        ).select_related('video')

        if not questions_qs.exists():
            return []

        clusters: Dict[str, Dict[str, Any]] = {}

        for comm in questions_qs:
            text = comm.text.strip()
            # Normalize key topic keywords for basic clustering
            normalized_key = self._extract_question_key(text)

            if normalized_key not in clusters:
                clusters[normalized_key] = {
                    'representative_question': text,
                    'frequency': 1,
                    'related_video_title': comm.video.title if comm.video else 'General Channel Content',
                    'comment_ids': [comm.comment_id],
                    'sample_text': text
                }
            else:
                clusters[normalized_key]['frequency'] += 1
                clusters[normalized_key]['comment_ids'].append(comm.comment_id)

        saved_questions: List[AudienceQuestion] = []
        for key, data in clusters.items():
            suggested_ans = self._generate_suggested_answer(data['representative_question'])
            faq, _ = AudienceQuestion.objects.update_or_create(
                channel=channel,
                organization=channel.organization,
                question_text=data['representative_question'],
                defaults={
                    'frequency': data['frequency'],
                    'related_video_title': data['related_video_title'],
                    'suggested_answer': suggested_ans,
                    'confidence': min(0.65 + (data['frequency'] * 0.05), 0.95),
                    'supporting_comment_ids': data['comment_ids'],
                    'status': 'UNANSWERED'
                }
            )
            saved_questions.append(faq)

        return saved_questions

    def _extract_question_key(self, text: str) -> str:
        lower = text.lower()
        if 'docker' in lower:
            return 'docker_setup'
        elif 'kubernetes' in lower or 'k8s' in lower:
            return 'kubernetes_guide'
        elif 'permission' in lower or 'denied' in lower:
            return 'permission_error'
        elif 'redis' in lower or 'celery' in lower:
            return 'redis_celery'
        elif 'install' in lower or 'setup' in lower:
            return 'installation_steps'
        else:
            words = [w for w in re.findall(r'\b\w{4,}\b', lower) if w not in ['what', 'when', 'where', 'which', 'this', 'that', 'from', 'have']]
            return '_'.join(words[:3]) or 'general_question'

    def _generate_suggested_answer(self, question: str) -> str:
        lower = question.lower()
        if 'permission' in lower or 'denied' in lower:
            return "Ensure your command line shell has appropriate write permissions or run within an elevated administrator session."
        elif 'docker' in lower:
            return "Verify that Docker Desktop is running and that WSL2 backend is properly configured."
        elif 'redis' in lower:
            return "Check if the local Redis daemon is listening on 127.0.0.1:6379 and that Celery broker URL matches settings."
        return "Please verify system prerequisites and inspect logs for specific error codes."

