import re
import logging
from typing import Dict, Any, List, Tuple

logger = logging.getLogger('tubepilot.ai_engine.quality_gate')

# Hallucinated or defective translation terms that indicate corrupted model output
DEFECTIVE_PHRASES = [
    r'चैरिटी',
    r'ग्राहक\s*नियमित',
    r'ग्राहक',
    r'विश्वासों\s*की\s*एक\s*चैरिटी',
    r'व्याख्या\s*कैसे\s*डाला\s*जा\s*सकता\s*है',
    r'क्रैश\s*कोर्स',
    r'Crash Course',
    r'Conceptual Architecture',
    r'Design Patterns',
    r'Zero Cost Guide',
    r'API Automation',
]

class ScriptQualityGate:
    """
    Deterministic Quality Gate enforcing language fluency, semantic relevance,
    structural integrity, and safety compliance across all generated scripts
    (both primary Ollama and fallback generated).
    """

    @staticmethod
    def evaluate(
        topic_title: str,
        script_text: str,
        language: str = 'en',
        title: str = '',
        format_type: str = 'SHORTS'
    ) -> Dict[str, Any]:
        """
        Runs comprehensive deterministic checks.
        Returns a dict:
        {
            'passed': bool,
            'score': float, # 0.0 to 1.0
            'reasons': List[str],
            'defect_flags': List[str]
        }
        """
        reasons = []
        defect_flags = []
        score = 1.0

        if not script_text or len(script_text.strip()) < 50:
            return {
                'passed': False,
                'score': 0.0,
                'reasons': ['Script is empty or severely truncated (<50 characters).'],
                'defect_flags': ['INCOMPLETE_SCRIPT']
            }

        combined_content = f"{title}\n{script_text}"

        # 1. Defective phrase check (broken machine translation / English loan word corruption)
        for pattern in DEFECTIVE_PHRASES:
            if re.search(pattern, combined_content, re.IGNORECASE):
                reasons.append(f"Contains defective/corrupted phrase matching pattern '{pattern}'.")
                defect_flags.append('CORRUPTED_PHRASE')
                score -= 0.4

        # 2. Hindi language coherence and script validation
        if language == 'hi' or any('\u0900' <= c <= '\u097F' for c in topic_title):
            devanagari_chars = len([c for c in script_text if '\u0900' <= c <= '\u097F'])
            latin_chars = len([c for c in script_text if 'a' <= c.lower() <= 'z'])
            total_alpha = devanagari_chars + latin_chars
            
            if total_alpha > 0 and (devanagari_chars / total_alpha) < 0.6:
                reasons.append(f"Insufficient Hindi script ratio ({devanagari_chars}/{total_alpha} alpha characters).")
                defect_flags.append('INSUFFICIENT_HINDI_CHARS')
                score -= 0.4

            # Check for broken repetition (same sentence repeated 3+ times)
            sentences = [s.strip() for s in re.split(r'[।\n!?]+', script_text) if len(s.strip()) > 10]
            sentence_counts = {}
            for s in sentences:
                sentence_counts[s] = sentence_counts.get(s, 0) + 1
                if sentence_counts[s] >= 3:
                    reasons.append(f"Excessive repetitive sentence detected: '{s[:40]}...'.")
                    defect_flags.append('REPETITIVE_CONTENT')
                    score -= 0.3
                    break

        # 3. Topic Relevance Check
        # Extract core keywords from topic_title (excluding common stopwords)
        stop_words = {'से', 'जुड़ी', 'और', 'उनके', 'का', 'के', 'की', 'में', 'पर', 'the', 'and', 'for', 'with', 'about', 'in', 'on'}
        topic_words = [w.strip('?,.!-:; ') for w in topic_title.split() if len(w.strip('?,.!-:; ')) > 2]
        keywords = [w for w in topic_words if w.lower() not in stop_words]
        
        matches = [kw for kw in keywords if kw.lower() in combined_content.lower()]
        keyword_coverage = len(matches) / len(keywords) if keywords else 1.0
        
        if keyword_coverage < 0.3:
            reasons.append(f"Low topic keyword coverage ({len(matches)}/{len(keywords)} keywords matched: {matches}).")
            defect_flags.append('OFF_TOPIC')
            score -= 0.35

        # 4. Mythology & Religious Fact Safety Guard
        # Disallow fabricating specific bogus scripture references or claiming absolute historical date for mythological events
        fabricated_patterns = [
            r'अध्याय\s*\d+\s*श्लोक\s*\d+',  # Fake chapter/verse citations without scripture name
            r'वैज्ञानिक\s*प्रमाण\s*मिल\s*गया\s*है\s*कि\s*ईश्वर', # Unsubstantiated absolute scientific proof claims
        ]
        for pat in fabricated_patterns:
            if re.search(pat, combined_content):
                reasons.append(f"Contains potentially unsubstantiated/fabricated scriptural claim: '{pat}'.")
                defect_flags.append('FABRICATED_CITATION')
                score -= 0.25

        # 5. Structure requirements (Hook + Content + Narration)
        has_hook = bool(re.search(r'(क्या\s*आप\s*जानते|रहस्य|जानिए|ever\s*wonder|did\s*you\s*know|\?)', script_text, re.IGNORECASE))
        if not has_hook and len(script_text) < 150:
            reasons.append("Script lacks a clear opening hook or engaging question.")
            defect_flags.append('MISSING_HOOK')
            score -= 0.2

        score = max(0.0, round(score, 2))
        passed = (score >= 0.7) and ('CORRUPTED_PHRASE' not in defect_flags) and ('OFF_TOPIC' not in defect_flags)

        return {
            'passed': passed,
            'score': score,
            'reasons': reasons,
            'defect_flags': defect_flags
        }
