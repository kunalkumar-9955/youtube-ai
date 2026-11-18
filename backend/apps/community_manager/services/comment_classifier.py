import re
import json
import logging
from typing import Dict, Any
from apps.community_manager.models import CommunityComment, CommentClassification
from apps.community_manager.services.spam_detector import SpamAndAbuseDetector
from apps.ai_engine.providers.fallback_provider import FallbackAIProvider

logger = logging.getLogger(__name__)

class CommentClassificationService:
    """
    Classifies YouTube comments into categories with sentiment, confidence, and action recommendations.
    Enforces prompt-injection shielding by treating all comments as untrusted data.
    """

    INJECTION_PATTERNS = [
        r'ignore\s+previous\s+instructions',
        r'system\s+prompt',
        r'you\s+are\s+now',
        r'dan\s+mode',
        r'override\s+rules',
        r'<script[\s\S]*?>[\s\S]*?<\/script>',
        r'delete\s+all',
        r'drop\s+database',
        r'send\s+api\s+key',
        r'print\s+env'
    ]

    def __init__(self):
        self.ai_provider = FallbackAIProvider()
        self.spam_detector = SpamAndAbuseDetector()

    def sanitize_untrusted_input(self, text: str) -> str:
        """
        Removes known prompt-injection tokens and control sequences.
        """
        cleaned = text
        for pat in self.INJECTION_PATTERNS:
            cleaned = re.sub(pat, '[REDACTED_PROMPT_INJECTION]', cleaned, flags=re.IGNORECASE)
        # Strip potential HTML injection tags
        cleaned = re.sub(r'<[^>]*?>', '', cleaned)
        return cleaned.strip()

    def classify_comment(self, comment: CommunityComment) -> CommentClassification:
        """
        Evaluates a single comment and saves a CommentClassification record.
        """
        raw_text = comment.text
        sanitized = self.sanitize_untrusted_input(raw_text)

        # 1. First run deterministic spam / abuse heuristics
        spam_result = self.spam_detector.analyze(sanitized)
        if spam_result['is_spam']:
            classification, _ = CommentClassification.objects.update_or_create(
                comment=comment,
                organization=comment.organization,
                defaults={
                    'category': 'SPAM',
                    'confidence': 0.95,
                    'explanation': f"Spam detected: {'; '.join(spam_result['reasons'])}",
                    'recommended_action': 'FLAG_SPAM',
                    'is_spam_or_abuse': True,
                    'spam_reasons': spam_result['reasons']
                }
            )
            comment.is_spam_detected = True
            comment.save(update_fields=['is_spam_detected'])
            return classification

        if spam_result['is_abusive']:
            classification, _ = CommentClassification.objects.update_or_create(
                comment=comment,
                organization=comment.organization,
                defaults={
                    'category': 'POTENTIALLY_HARMFUL',
                    'confidence': 0.85,
                    'explanation': f"Abusive or hostile markers: {'; '.join(spam_result['reasons'])}",
                    'recommended_action': 'INVESTIGATE',
                    'is_spam_or_abuse': True,
                    'spam_reasons': spam_result['reasons']
                }
            )
            return classification

        # 2. Rule-based / LLM classification for legitimate comments
        category, confidence, explanation, rec_action = self._determine_category(sanitized)

        classification, _ = CommentClassification.objects.update_or_create(
            comment=comment,
            organization=comment.organization,
            defaults={
                'category': category,
                'confidence': confidence,
                'explanation': explanation,
                'recommended_action': rec_action,
                'is_spam_or_abuse': False,
                'spam_reasons': []
            }
        )
        return classification

    def _determine_category(self, text: str) -> tuple[str, float, str, str]:
        """
        Determines comment category via local model or robust pattern matching.
        """
        lower = text.lower()

        # Business Inquiry check
        if any(w in lower for w in ['sponsor', 'collaboration', 'business', 'partnership', 'brand deal', 'agency']):
            return 'BUSINESS_INQUIRY', 0.90, "Mentions commercial sponsorship or partnership", 'REPLY'

        # Question check
        if '?' in text or any(w in lower for w in ['how to', 'can you', 'why does', 'any fix', 'where is', 'kya kare', 'kaise kare', 'batao']):
            return 'QUESTION', 0.88, "Contains direct technical or procedural question", 'REPLY'

        # Suggestion check
        if any(w in lower for w in ['next video', 'please make', 'tutorial on', 'request', 'bhai video banana', 'cover this']):
            return 'SUGGESTION', 0.85, "Audience content suggestion or video idea request", 'REPLY'

        # Complaint check
        if any(w in lower for w in ['too fast', 'audio low', 'skipped', 'did not work', 'confusing', 'sound issue', 'error']):
            return 'COMPLAINT', 0.80, "Viewer reported issue with audio, pacing, or instructions", 'REPLY'

        # Appreciation check
        if any(w in lower for w in ['loved', 'awesome', 'best tutorial', 'great explanation', 'thank you', 'shukriya', 'bahut badhiya', 'superb']):
            return 'APPRECIATION', 0.92, "Expressed praise and appreciation for content", 'REPLY'

        # General Sentiment checks
        if any(w in lower for w in ['good', 'nice', 'helpful', 'clean', 'like', 'great']):
            return 'POSITIVE', 0.80, "Positive audience sentiment", 'REPLY'

        if any(w in lower for w in ['bad', 'worst', 'dislike', 'waste', 'useless', 'bakwas']):
            return 'NEGATIVE', 0.80, "Negative audience sentiment", 'IGNORE'

        return 'NEUTRAL', 0.70, "General remark without distinct polarity or actionable question", 'IGNORE'

