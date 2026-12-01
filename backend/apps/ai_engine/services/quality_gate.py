import re
import logging
from typing import Dict, Any, List, Optional

logger = logging.getLogger('tubepilot.ai_engine.quality_gate')

# Hallucinated, corrupted, or broken translation terms
DEFECTIVE_PHRASES = [
    r'चैरिटी',
    r'ग्राहक\s*नियमित',
    r'\bग्राहक\b',
    r'विश्वासों\s*की\s*एक\s*चैरिटी',
    r'व्याख्या\s*कैसे\s*डाला\s*जा\s*सकता\s*है',
    r'\bरैर\b',
    r'से\s*कम\s*योजना',
    r'क्रैश\s*कोर्स',
    r'Crash\s*Course',
    r'Conceptual\s*Architecture',
    r'Design\s*Patterns',
    r'Zero\s*Cost\s*Guide',
    r'API\s*Automation',
]

# Boilerplate filler phrases that mimic substance without providing actual topic knowledge
GENERIC_FILLER_PATTERNS = [
    r'केवल\s*कथाएँ\s*नहीं\s*हैं,\s*बल्कि\s*इनके\s*पीछे\s*छुपा\s*है',
    r'भारतीय\s*संस्कृति\s*के\s*मूल\s*तत्व\s*और\s*भक्ति\s*मार्ग\s*को\s*आत्मसात',
    r'Everything\s*you\s*need\s*to\s*know\s*about\s+.+\s+in\s+one\s+concise\s+guide',
    r'Understanding\s+the\s+key\s+elements\s+of\s+.+\s+is\s+critical\s+for\s+real\s+results',
    r'A\s+structured\s+journey\s+unpacking\s+the\s+core\s+principles',
]

CRITICAL_BLOCKERS = {
    'INCOMPLETE_SCRIPT',
    'CORRUPTED_PHRASE',
    'NONSENSICAL_HINDI',
    'INSUFFICIENT_HINDI_CHARS',
    'OFF_TOPIC',
    'FABRICATED_CITATION',
    'UNSUPPORTED_FACT_AS_PROOF',
    'GENERIC_FILLER',
    'LOW_INFORMATION_DEPTH',
    'REPEATED_POINTS',
    'MISSING_REQUESTED_POINTS',
    'MISSING_SCENES_OR_NARRATION',
}


def strip_production_directions(text: str) -> str:
    """Removes inline stage directions or camera tags so TTS narration is clean spoken speech."""
    if not text:
        return ''
    cleaned = re.sub(r'\[[^\]]{1,80}\]', ' ', text)
    cleaned = re.sub(r'\((?:pause|music|sfx|camera|visual|cut|zoom)[^)]*\)', ' ', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'\*\*(?:Narrator|Voiceover|Visual|Scene\s*\d+)\s*:?\*\*', ' ', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'(?:^|\n)\s*(?:SCENE\s*\d+|VISUAL\s*CUE)\s*:[^\n]*', ' ', cleaned, flags=re.IGNORECASE)
    return re.sub(r'\s+', ' ', cleaned).strip()


def _get_speech_rate_wps(language: str = 'en') -> float:
    """Resolve configurable words-per-second speech rate from Django settings safely."""
    default_hi = 2.2
    default_en = 2.5
    try:
        from django.conf import settings
        if settings.configured:
            if language == 'hi':
                return float(getattr(settings, 'HINDI_SPEECH_RATE_WPS', default_hi))
            return float(getattr(settings, 'ENGLISH_SPEECH_RATE_WPS', default_en))
    except Exception:
        pass
    return default_hi if language == 'hi' else default_en


def estimate_spoken_duration(text: str, language: str = 'en') -> Dict[str, Any]:
    """Estimates realistic spoken duration based on clean narration word count and speech rate."""
    clean = strip_production_directions(text)
    words = [w for w in clean.split() if w.strip()]
    wc = len(words)
    wps = _get_speech_rate_wps(language)
    est_sec = max(int(round(wc / wps)), 1) if wc > 0 else 0
    return {'word_count': wc, 'estimated_duration_sec': est_sec, 'speech_rate_wps': wps}


def _jaccard_similarity(text_a: str, text_b: str) -> float:
    words_a = {w.strip('।,.!?-:;"\'') for w in text_a.lower().split() if len(w.strip('।,.!?-:;"\'')) > 2}
    words_b = {w.strip('।,.!?-:;"\'') for w in text_b.lower().split() if len(w.strip('।,.!?-:;"\'')) > 2}
    if not words_a or not words_b:
        return 0.0
    return len(words_a & words_b) / float(len(words_a | words_b))


class ScriptQualityGate:
    """
    100-Point Deterministic Script Quality Scoring System enforcing:
      1. Topic relevance (15)
      2. Factual support & claim safety (20)
      3. Actual information & content depth (20)
      4. Language fluency (15)
      5. Structure & storytelling (10)
      6. Repetition & originality (10)
      7. Voice & visual readiness (10)
    Enforces identical standards on both primary Ollama and fallback providers.
    """

    @staticmethod
    def _extract_requested_count(topic_title: str) -> Optional[int]:
        m = re.search(r'\b([2-9]|10)\b', topic_title)
        if m:
            return int(m.group(1))
        hindi_nums = {'दो': 2, 'तीन': 3, 'चार': 4, 'पांच': 5, 'पाँच': 5, 'सात': 7, 'दस': 10}
        for w, val in hindi_nums.items():
            if w in topic_title:
                return val
        return None

    @staticmethod
    def evaluate(
        topic_title: str,
        script_text: str,
        language: str = 'en',
        title: str = '',
        format_type: str = 'SHORTS',
        content_points: Optional[List[Dict[str, Any]]] = None,
        scenes: Optional[List[Dict[str, Any]]] = None,
        sources_notes: Optional[List[Dict[str, Any]]] = None,
        require_scenes: bool = True,
    ) -> Dict[str, Any]:
        """
        Evaluates a script deterministically out of 100 points.
        Returns normalized score (0.0-1.0), score_100 (0-100), breakdown, defect_flags, reasons,
        recommended_status ('PENDING_APPROVAL' | 'QUALITY_FAILED' | 'NEEDS_REVISION'),
        and voice/visual readiness metadata.
        """
        reasons: List[str] = []
        defect_flags: List[str] = []

        is_hi = language == 'hi' or any('\u0900' <= c <= '\u097F' for c in topic_title)
        fmt = (format_type or 'SHORTS').upper()
        pts = content_points or []
        sc_list = scenes if scenes is not None else []

        clean_spoken = strip_production_directions(script_text or '')
        duration_info = estimate_spoken_duration(clean_spoken, 'hi' if is_hi else 'en')
        word_count = duration_info['word_count']
        est_duration = duration_info['estimated_duration_sec']

        if not script_text or len(script_text.strip()) < 60 or word_count < 12:
            return {
                'passed': False,
                'score': 0.0,
                'score_100': 0,
                'breakdown': {
                    'topic_relevance': 0,
                    'factual_support': 0,
                    'content_depth': 0,
                    'language_fluency': 0,
                    'structure_storytelling': 0,
                    'repetition_originality': 0,
                    'voice_visual_readiness': 0,
                },
                'reasons': ['Script is empty or severely truncated (<60 chars / <12 words).'],
                'defect_flags': ['INCOMPLETE_SCRIPT'],
                'recommended_status': 'QUALITY_FAILED',
                'word_count': word_count,
                'estimated_duration_sec': est_duration,
                'voice_readiness': {'ready': False, 'clean_narration': clean_spoken},
                'visual_readiness': {'ready': False, 'scenes_count': len(sc_list)},
            }

        combined_content = f"{title}\n{script_text}"

        # ---------------------------------------------------------
        # 1. TOPIC RELEVANCE (Max 15)
        # ---------------------------------------------------------
        relevance_score = 15
        stop_words = {
            'से', 'जुड़ी', 'और', 'उनके', 'का', 'के', 'की', 'में', 'पर', 'को', 'एक', 'है', 'हैं',
            'अर्थ', 'the', 'and', 'for', 'with', 'about', 'in', 'on', 'to', 'of', 'top'
        }
        topic_words = [w.strip('?,.!-:; ') for w in topic_title.split() if len(w.strip('?,.!-:; ')) > 1]
        keywords = [w for w in topic_words if w.lower() not in stop_words and not w.isdigit()]
        matches = [kw for kw in keywords if kw.lower() in combined_content.lower()]
        keyword_coverage = len(matches) / len(keywords) if keywords else 1.0

        if keyword_coverage < 0.35:
            reasons.append(f"Off-topic: insufficient keyword overlap ({len(matches)}/{len(keywords)} matched: {matches}).")
            defect_flags.append('OFF_TOPIC')
            relevance_score = 0
        elif keyword_coverage < 0.6:
            relevance_score -= 5

        # Detect unrelated tech contamination inside non-tech topics
        non_tech_topic = not any(t in topic_title.lower() for t in ['api', 'python', 'fastapi', 'django', 'docker', 'code', 'software', 'ai', 'app', 'tech'])
        if non_tech_topic and re.search(r'(Conceptual\s*Architecture|Design\s*Patterns|FastAPI|Docker|Kubernetes|Microservices|Crash\s*Course|माइक्रोसर्विसेज)', combined_content, re.IGNORECASE):
            reasons.append("Unrelated technology/software terminology detected inside non-technical topic.")
            defect_flags.append('OFF_TOPIC')
            relevance_score = 0

        # ---------------------------------------------------------
        # 2. FACTUAL SUPPORT & CLAIM SAFETY (Max 20)
        # ---------------------------------------------------------
        factual_score = 20
        fabricated_patterns = [
            r'अध्याय\s*\d+\s*श्लोक\s*\d+',
            r'\b(?:Verse|Chapter)\s*\d+[:.]\d+\b',
            r'https?://(?:www\.)?youtube\.com/watch\?v=sample\d*',
        ]
        for pat in fabricated_patterns:
            if re.search(pat, combined_content, re.IGNORECASE):
                reasons.append(f"Fabricated citation or placeholder URL detected matching '{pat}'.")
                defect_flags.append('FABRICATED_CITATION')
                factual_score = 0

        unproven_proof_patterns = [
            r'वैज्ञानिक\s*प्रमाण\s*मिल\s*गया\s*है\s*कि',
            r'(?:100%|scientifically|historically)\s*proven\s*(?:historical\s*)?fact\s*that\s*(?:god|shiva|myth)',
            r'इतिहास\s*में\s*शत-प्रतिशत\s*सिद्ध\s*हो\s*चुका\s*है\s*कि\s*भगवान',
        ]
        for pat in unproven_proof_patterns:
            if re.search(pat, combined_content, re.IGNORECASE):
                reasons.append("Presents mythological or unverified religious claim as proven historical/scientific fact.")
                defect_flags.append('UNSUPPORTED_FACT_AS_PROOF')
                factual_score = max(0, factual_score - 15)

        myth_topic = any(t in topic_title.lower() for t in ['शिव', 'पौराणिक', 'मान्यता', 'रामायण', 'महाभारत', 'कृष्ण', 'पुराण', 'shiva', 'myth', 'purana'])
        if myth_topic:
            attribution_terms = ['मान्यता', 'परंपरा', 'कथा', 'प्रतीक', 'पुराण', 'विश्वास', 'आध्यात्मिक', 'tradition', 'belief', 'symbol', 'myth', 'according']
            if not any(t in combined_content.lower() for t in attribution_terms):
                reasons.append("Mythology topic lacks clear attribution distinguishing belief, tradition, or symbolism.")
                factual_score = max(0, factual_score - 8)

        # ---------------------------------------------------------
        # 3. ACTUAL INFORMATION & CONTENT DEPTH (Max 20)
        # ---------------------------------------------------------
        depth_score = 20
        for g_pat in GENERIC_FILLER_PATTERNS:
            if re.search(g_pat, combined_content, re.IGNORECASE):
                reasons.append("Excessive generic boilerplate filler detected instead of concrete topic information.")
                defect_flags.append('GENERIC_FILLER')
                depth_score = max(0, depth_score - 14)

        # Measure unique information beyond repeating the topic title
        stripped_without_title = combined_content.replace(topic_title, ' ').replace(title or '', ' ')
        novel_words = [w for w in stripped_without_title.split() if len(w.strip('।,.!?-:;')) > 1]
        min_novel = 35 if fmt == 'SHORTS' else 85
        if len(novel_words) < min_novel:
            reasons.append(f"Low information depth: only {len(novel_words)} non-title words (minimum {min_novel} required for {fmt}).")
            defect_flags.append('LOW_INFORMATION_DEPTH')
            depth_score = max(0, depth_score - 12)

        # Check requested N points if topic specifies a number (e.g., 5 points)
        requested_n = ScriptQualityGate._extract_requested_count(topic_title)
        if requested_n and requested_n >= 2:
            # Count points from structured content_points OR numbered bullets in text
            distinct_points = []
            if pts:
                for p in pts:
                    exp = str(p.get('explanation', '')).strip()
                    hdg = str(p.get('heading', '')).strip()
                    if len(exp.split()) >= 6 and hdg:
                        distinct_points.append(f"{hdg}: {exp}")
            else:
                bullet_matches = re.findall(r'(?:^|\n)\s*(?:\d+[\.\)]|पहल[ाी]|दूसर[ाी]|तीसर[ाी]|चौथ[ाी]|पाँचव[ाी]|पांचव[ाी])\s*[:.\-]?\s*([^\n]+)', script_text)
                distinct_points = [b.strip() for b in bullet_matches if len(b.strip().split()) >= 6]

            if len(distinct_points) < requested_n:
                reasons.append(f"Topic requested {requested_n} points, but only {len(distinct_points)} substantive distinct points were found.")
                defect_flags.append('MISSING_REQUESTED_POINTS')
                depth_score = max(0, depth_score - 12)

        # ---------------------------------------------------------
        # 4. LANGUAGE FLUENCY (Max 15)
        # ---------------------------------------------------------
        fluency_score = 15
        for pattern in DEFECTIVE_PHRASES:
            if re.search(pattern, combined_content, re.IGNORECASE):
                reasons.append(f"Corrupted/defective wording detected matching '{pattern}'.")
                defect_flags.append('CORRUPTED_PHRASE')
                fluency_score = 0

        if is_hi:
            devanagari_chars = len([c for c in clean_spoken if '\u0900' <= c <= '\u097F'])
            latin_chars = len([c for c in clean_spoken if 'a' <= c.lower() <= 'z'])
            total_alpha = devanagari_chars + latin_chars
            ratio = (devanagari_chars / total_alpha) if total_alpha > 0 else 0.0
            if ratio < 0.72:
                reasons.append(f"Insufficient Devanagari Hindi ratio ({devanagari_chars}/{total_alpha} = {ratio:.2f}; expected >= 0.72).")
                defect_flags.append('INSUFFICIENT_HINDI_CHARS')
                fluency_score = max(0, fluency_score - 10)
            if not re.search(r'[।?!]', script_text):
                fluency_score = max(0, fluency_score - 3)
        else:
            latin_chars = len([c for c in clean_spoken if 'a' <= c.lower() <= 'z'])
            if latin_chars < 40:
                reasons.append("Insufficient English prose content.")
                fluency_score = max(0, fluency_score - 10)

        # ---------------------------------------------------------
        # 5. STRUCTURE & STORYTELLING (Max 10)
        # ---------------------------------------------------------
        structure_score = 10
        has_hook = bool(re.search(r'(क्या\s*आप|जानते|रहस्य|जानिए|ever\s*wonder|did\s*you\s*know|discover|why\s+|\?)', script_text[:240], re.IGNORECASE))
        has_cta = bool(re.search(r'(सब्सक्राइब|लाइक|कमेंट|शेयर|subscribe|like|comment|share|follow)', script_text[-260:], re.IGNORECASE))

        if not has_hook:
            reasons.append("Missing engaging opening hook in the first few lines.")
            structure_score -= 4
        if not has_cta:
            reasons.append("Missing natural closing call-to-action (CTA).")
            structure_score -= 3

        if fmt == 'SHORTS' and est_duration > 75:
            reasons.append(f"Shorts duration estimate ({est_duration}s) exceeds 60-75s spoken target; consider LONG_FORM or tightening narration.")
            structure_score -= 2
        elif fmt == 'LONG_FORM' and word_count < 85:
            reasons.append(f"Long-form script too brief ({word_count} spoken words).")
            structure_score -= 3
        structure_score = max(0, structure_score)

        # ---------------------------------------------------------
        # 6. REPETITION & ORIGINALITY (Max 10)
        # ---------------------------------------------------------
        originality_score = 10
        title_occurrences = script_text.count(topic_title) if topic_title else 0
        if title_occurrences >= 3:
            reasons.append(f"Topic title repeated verbatim {title_occurrences} times as padding.")
            defect_flags.append('REPEATED_POINTS')
            originality_score -= 6

        sentences = [s.strip() for s in re.split(r'[।\n!?]+', clean_spoken) if len(s.strip()) > 12]
        seen_sents: Dict[str, int] = {}
        for s in sentences:
            seen_sents[s] = seen_sents.get(s, 0) + 1
            if seen_sents[s] >= 2:
                reasons.append(f"Duplicate sentence repeated: '{s[:45]}...'.")
                defect_flags.append('REPEATED_POINTS')
                originality_score -= 6
                break

        # Check semantic similarity between structured points if present
        if len(pts) >= 2 and 'REPEATED_POINTS' not in defect_flags:
            for i in range(len(pts)):
                for j in range(i + 1, len(pts)):
                    t1 = f"{pts[i].get('heading', '')} {pts[i].get('explanation', '')}"
                    t2 = f"{pts[j].get('heading', '')} {pts[j].get('explanation', '')}"
                    if _jaccard_similarity(t1, t2) >= 0.72:
                        reasons.append(f"Points {i + 1} and {j + 1} contain nearly identical explanations.")
                        defect_flags.append('REPEATED_POINTS')
                        originality_score -= 6
                        break
                if 'REPEATED_POINTS' in defect_flags:
                    break
        originality_score = max(0, originality_score)

        # ---------------------------------------------------------
        # 7. VOICE & VISUAL READINESS (Max 10)
        # ---------------------------------------------------------
        readiness_score = 10
        voice_ready = True
        visual_ready = True

        if require_scenes and len(sc_list) < 2:
            reasons.append("Missing scene-by-scene breakdown (at least 2 scenes with visual cues and narration required).")
            defect_flags.append('MISSING_SCENES_OR_NARRATION')
            readiness_score = 0
            voice_ready = False
            visual_ready = False
        elif sc_list:
            scene_dur_sum = 0
            for idx, sc in enumerate(sc_list):
                vc = str(sc.get('visual_cue', '')).strip()
                narr = str(sc.get('narration') or sc.get('audio_narration') or '').strip()
                sdur = int(sc.get('estimated_duration_sec') or sc.get('duration_sec') or 0)
                scene_dur_sum += sdur

                if not vc:
                    reasons.append(f"Scene {idx + 1} is missing visual cue description.")
                    defect_flags.append('MISSING_SCENES_OR_NARRATION')
                    readiness_score = max(0, readiness_score - 4)
                    visual_ready = False
                if not narr or len(narr.split()) < 3:
                    reasons.append(f"Scene {idx + 1} is missing spoken narration.")
                    defect_flags.append('MISSING_SCENES_OR_NARRATION')
                    readiness_score = max(0, readiness_score - 4)
                    voice_ready = False
                elif re.search(r'(\[(?:Camera|Visual|B-Roll)|VISUAL\s*CUE:|SCENE\s*\d+:)', narr, re.IGNORECASE):
                    reasons.append(f"Scene {idx + 1} narration mixes production cues into spoken dialogue.")
                    readiness_score = max(0, readiness_score - 3)
                    voice_ready = False

            if scene_dur_sum > 0 and est_duration > 0:
                diff_ratio = abs(scene_dur_sum - est_duration) / max(est_duration, 1)
                if diff_ratio > 0.65:
                    reasons.append(f"Scene duration total ({scene_dur_sum}s) diverges substantially from spoken word estimate ({est_duration}s).")
                    readiness_score = max(0, readiness_score - 2)

        # Total 100-pt calculation
        breakdown = {
            'topic_relevance': relevance_score,
            'factual_support': factual_score,
            'content_depth': depth_score,
            'language_fluency': fluency_score,
            'structure_storytelling': structure_score,
            'repetition_originality': originality_score,
            'voice_visual_readiness': readiness_score,
        }
        total_100 = sum(breakdown.values())
        threshold = 75 if fmt == 'SHORTS' else 80

        has_critical = any(flag in CRITICAL_BLOCKERS for flag in defect_flags)
        passed = (total_100 >= threshold) and (not has_critical)

        if passed:
            recommended_status = 'PENDING_APPROVAL'
        elif total_100 < 60 or any(f in defect_flags for f in ['CORRUPTED_PHRASE', 'OFF_TOPIC', 'FABRICATED_CITATION', 'GENERIC_FILLER', 'INCOMPLETE_SCRIPT', 'REPEATED_POINTS']):
            recommended_status = 'QUALITY_FAILED'
        else:
            recommended_status = 'NEEDS_REVISION'

        return {
            'passed': passed,
            'score': round(total_100 / 100.0, 2),
            'score_100': total_100,
            'threshold': threshold,
            'breakdown': breakdown,
            'reasons': reasons,
            'defect_flags': sorted(list(set(defect_flags))),
            'recommended_status': recommended_status,
            'word_count': word_count,
            'estimated_duration_sec': est_duration,
            'voice_readiness': {
                'ready': voice_ready,
                'word_count': word_count,
                'estimated_duration_sec': est_duration,
                'clean_narration_preview': clean_spoken[:240],
            },
            'visual_readiness': {
                'ready': visual_ready,
                'scenes_count': len(sc_list),
                'renderer_mode': 'STATIC_STORYBOARD_SLIDESHOW',
                'is_motion_video': False,
            },
        }
