import re
from typing import Dict, Any, List

class SpamAndAbuseDetector:
    """
    Detects spam, phishing, scam comments, and suspicious links.
    All detection flags serve as recommendations for human moderation.
    Never automatically deletes comments or bans accounts.
    """

    SUSPICIOUS_DOMAINS = [
        r'bit\.ly', r'tinyurl\.com', r't\.me', r'wa\.me', r'whatsapp',
        r't\.co', r'\.xyz', r'\.top', r'\.ru', r'telegram', r'free-gift'
    ]

    SCAM_KEYWORDS = [
        r'whatsapp\s*\+?\d+', r'earn\s*\$?\d+\s*daily', r'crypto\s*investment',
        r'double\s*your\s*money', r'contact\s*me\s*on\s*telegram',
        r'inbox\s*me\s*on\s*instagram', r'guaranteed\s*profit', r'trading\s*expert',
        r'giveaway\s*winner', r'claim\s*prize'
    ]

    ABUSIVE_KEYWORDS = [
        r'\bhate\b', r'\bidiot\b', r'\btrash\b', r'\bkill\b', r'\bscammer\b'
    ]

    def analyze(self, text: str) -> Dict[str, Any]:
        """
        Analyzes comment text for suspicious patterns.
        """
        reasons: List[str] = []
        is_spam = False
        lower_text = text.lower()

        # 1. URL & Link analysis
        for domain_pattern in self.SUSPICIOUS_DOMAINS:
            if re.search(domain_pattern, lower_text):
                reasons.append(f"Contains suspicious domain or link pattern: {domain_pattern}")
                is_spam = True

        # 2. Financial scam & WhatsApp pattern analysis
        for scam_pat in self.SCAM_KEYWORDS:
            if re.search(scam_pat, lower_text):
                reasons.append(f"Matches scam or unsolicited contact pattern: {scam_pat}")
                is_spam = True

        # 3. Excessive repetitive characters / bot patterns (e.g. 'aaaaaaa', '$$$$$$')
        if re.search(r'(.)\1{6,}', text):
            reasons.append("Contains excessive repetitive characters (bot-like syntax)")
            is_spam = True

        # 4. Potentially abusive or toxic content
        is_abusive = False
        for abuse_pat in self.ABUSIVE_KEYWORDS:
            if re.search(abuse_pat, lower_text):
                reasons.append(f"Contains flagged inflammatory or abusive keyword: {abuse_pat}")
                is_abusive = True

        if is_spam:
            rec_action = 'FLAG_SPAM'
        elif is_abusive:
            rec_action = 'INVESTIGATE'
        else:
            rec_action = 'IGNORE'

        return {
            'is_spam_or_abuse': is_spam or is_abusive,
            'is_spam': is_spam,
            'is_abusive': is_abusive,
            'reasons': reasons,
            'recommended_action': rec_action
        }

