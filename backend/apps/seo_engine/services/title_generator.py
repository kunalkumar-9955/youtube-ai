from typing import List, Dict, Any
from apps.ai_engine.providers.factory import get_ai_provider

class AITitleGenerator:
    """
    Generates structured, search-intent-aligned YouTube title variations
    in English, Hindi, and Hinglish for Long-form and Shorts.
    Complies with free-first local AI execution and anti-hype policies.
    """

    INTENT_TEMPLATES = {
        'en': {
            'LONG_FORM': [
                ("How to {topic}: Complete Step-by-Step Guide", "HOW_TO"),
                ("{topic} Explained: What Beginners Need to Know", "EXPLAINER"),
                ("Top 5 {topic} Secrets & Best Practices", "LISTICLE"),
                ("The Truth About {topic}: Deep Dive & Architecture", "DEEP_DIVE"),
                ("Mastering {topic} in 2026: Hands-On Tutorial", "CASE_STUDY"),
            ],
            'SHORTS': [
                ("Stop Doing {topic} Like This! #shorts", "SHORTS_HOOK"),
                ("The 1 {topic} Trick You Never Knew #shorts", "SHORTS_HOOK"),
                ("Quick {topic} Hack That Changes Everything #shorts", "SHORTS_HOOK"),
            ]
        },
        'hi': {
            'LONG_FORM': [
                ("{topic} कैसे काम करता है? पूरी जानकारी हिंदी में", "EXPLAINER"),
                ("{topic} सीखें शुरुआत से: Step-by-Step ट्यूटोरियल", "HOW_TO"),
                ("{topic} के 5 सबसे बड़े फायदे और नियम", "LISTICLE"),
                ("{topic} की सच्चाई: क्या यह वाकई काम करता है?", "DEEP_DIVE"),
            ],
            'SHORTS': [
                ("{topic} की ये ट्रिक कभी मत भूलना! #shorts", "SHORTS_HOOK"),
                ("{topic} सिर्फ 60 सेकंड में समझें #shorts", "SHORTS_HOOK"),
            ]
        },
        'hinglish': {
            'LONG_FORM': [
                ("{topic} Setup Kaise Karein? Complete Guide", "HOW_TO"),
                ("{topic} Explained in Simple Hindi & English", "EXPLAINER"),
                ("{topic} Ke Top 5 Mistakes Jo Sabhi Karte Hain", "LISTICLE"),
                ("{topic} Complete Roadmap: Zero Se Hero", "DEEP_DIVE"),
            ],
            'SHORTS': [
                ("{topic} Ki Yeh Mistake Mat Karna! #shorts", "SHORTS_HOOK"),
                ("{topic} Quick Tips in 60 Seconds #shorts", "SHORTS_HOOK"),
            ]
        }
    }

    def __init__(self, provider=None):
        self.provider = provider or get_ai_provider()

    def generate_titles(
        self,
        topic: str,
        script_summary: str = "",
        language: str = "en",
        video_format: str = "LONG_FORM",
        channel_name: str = ""
    ) -> List[Dict[str, Any]]:
        lang_key = language.lower() if language.lower() in ['en', 'hi', 'hinglish'] else 'en'
        fmt_key = 'SHORTS' if video_format.upper() == 'SHORTS' else 'LONG_FORM'
        
        # Try local LLM structured generation first
        prompt = (
            f"Generate 5 YouTube video title suggestions for topic '{topic}' in language '{lang_key}'.\n"
            f"Format: {fmt_key}. Target Audience: Content creators and professionals.\n"
            f"Script summary: {script_summary[:300]}\n"
            f"Include the exact topic name '{topic}' in each title option for search optimization. Return clean title options with clear search intent. Avoid clickbait or unsubstantiated claims."
        )
        if fmt_key == 'SHORTS':
            prompt += "\nFor Shorts format, always include #Shorts hashtag in each title."

        suggestions = []
        try:
            res = self.provider.generate(prompt)
            raw_text = res.get('text', '') if isinstance(res, dict) else str(res or '')
            lines = [l.strip().strip('0123456789.-* "') for l in raw_text.split('\n') if len(l.strip()) > 10]
            if len(lines) >= 3:
                for line in lines[:5]:
                    if fmt_key == 'SHORTS' and '#shorts' not in line.lower():
                        line = f"{line} #Shorts"
                    suggestions.append(self._analyze_title(line, topic, "SEARCH_INTENT"))
        except Exception:
            pass

        # If LLM didn't return enough or failed, use deterministic templates
        if len(suggestions) < 3:
            templates = self.INTENT_TEMPLATES.get(lang_key, self.INTENT_TEMPLATES['en']).get(fmt_key, [])
            for tmpl, intent in templates:
                title = tmpl.format(topic=topic)
                suggestions.append(self._analyze_title(title, topic, intent))

        return suggestions

    def _analyze_title(self, title: str, main_keyword: str, intent: str) -> Dict[str, Any]:
        char_count = len(title)
        warnings = []
        if char_count > 70:
            warnings.append("Title exceeds 70 characters; may be truncated on mobile devices.")
        if char_count < 25:
            warnings.append("Title is very short; consider adding context or search keywords.")
        if main_keyword.lower() not in title.lower():
            warnings.append("Focus keyword not explicitly present in title.")

        return {
            "title": title,
            "char_count": char_count,
            "main_keyword": main_keyword,
            "intent": intent,
            "rationale": f"Designed for search intent '{intent}' targeting viewers seeking practical information.",
            "warnings": warnings,
            "is_valid_length": 25 <= char_count <= 100
        }
