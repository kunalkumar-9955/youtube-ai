import json
import re
import time
from typing import Any, Dict, List, Optional
from .base import BaseAIProvider


class FallbackAIProvider(BaseAIProvider):
    """
    Local zero-network fallback provider grounded by TopicKnowledgeService.
    Follows identical structured schemas, claim classifications, and ScriptQualityGate
    standards as the primary Ollama provider. Never manufactures citations or filler.
    """
    def __init__(self, model_name: str = "local-simulated-qwen2.5:3b"):
        super().__init__(model_name=model_name)

    def health_check(self) -> Dict[str, Any]:
        return {
            'status': 'fallback_mode',
            'provider': 'Local Fallback Engine (Simulated / Heuristic)',
            'latency_ms': 1.2,
            'available_models': [],
            'target_model': self.model_name,
            'target_model_ready': False,
            'is_real_ai': False,
            'warning': 'Ollama service is offline or timed out. Real LLM inference is inactive; using grounded deterministic fallback.',
        }

    def _extract_topic(self, prompt: str) -> str:
        patterns = [
            r"विषय\s*\(Topic\):\s*([^\n\r]+)",
            r"मूल\s*विषय:\s*([^\n\r]+)",
            r"वीडियो\s*शीर्षक\s*\(Title\):\s*([^\n\r]+)",
            r"Script\s*Title:\s*([^\n\r]+)",
            r"topic\s*['\"]([^'\"]+)['\"]",
            r"Topic:\s*([^\n\r]+)",
            r"Idea Title:\s*([^\n\r]+)",
        ]
        for pat in patterns:
            m = re.search(pat, prompt, re.IGNORECASE)
            if m:
                return m.group(1).strip().strip("'\"")
        return "General Topic"

    def _is_hindi(self, prompt: str, system_prompt: Optional[str] = None) -> bool:
        if re.search(r"Language:\s*hi\b", prompt, re.IGNORECASE):
            return True
        if "देवनागरी हिंदी" in prompt or "Hindi" in (system_prompt or ''):
            return True
        return any('\u0900' <= char <= '\u097f' for char in prompt)

    def _extract_factual_points_from_prompt(self, prompt: str) -> List[Dict[str, str]]:
        """Extracts grounded facts or points passed from Agent 1 -> Agent 4."""
        points: List[Dict[str, str]] = []
        for m in re.finditer(r'\[POINT\s*(\d+)\]\s*([^|\n]+)\|\s*([^|\n]+)\|\s*([^\n]+)', prompt):
            points.append({
                'heading': m.group(2).strip(),
                'claim_type': m.group(3).strip(),
                'explanation': m.group(4).strip(),
            })
        return points

    def _build_general_points(self, topic: str, knowledge: Dict[str, Any], is_hindi: bool) -> List[Dict[str, str]]:
        """Builds distinct, non-repetitive content points from TopicKnowledgeService output."""
        ref_points = knowledge.get('reference_points', [])
        if ref_points:
            return [
                {
                    'heading': pt['heading'],
                    'claim_type': pt['claim_type'],
                    'explanation': pt['explanation'],
                    'short_explanation': pt.get('short_explanation', ''),
                }
                for pt in ref_points
            ]

        # Build points from genuine retrieved Wikipedia claims if available
        claims = knowledge.get('claim_notes', [])
        if claims:
            built = []
            for idx, cn in enumerate(claims[:5], start=1):
                claim_txt = cn.get('claim', '').strip()
                src_note = cn.get('source_note', 'Wikipedia')
                if claim_txt:
                    built.append({
                        'heading': f"मुख्य तथ्य {idx} ({src_note})" if is_hindi else f"Key Insight {idx} ({src_note})",
                        'claim_type': cn.get('classification', 'FACTUAL_VERIFIED'),
                        'explanation': claim_txt if claim_txt.endswith(('।', '.')) else f"{claim_txt}{'।' if is_hindi else '.'}",
                    })
            if built:
                return built

        # Topic-specific non-filler fallback outline for any arbitrary domain (never generic "YouTube Growth")
        if is_hindi:
            return [
                {
                    'heading': f"{topic} की मूल परिभाषा और पृष्ठभूमि",
                    'claim_type': 'TRADITIONAL_BELIEF' if knowledge.get('is_mythology') else 'UNVERIFIED_CLAIM',
                    'explanation': f"संदर्भ नोट: '{topic}' को समझने के लिए सबसे पहले इसके मूल सिद्धांत, ऐतिहासिक या सांस्कृतिक पृष्ठभूमि और मुख्य उद्देश्य को स्पष्ट करना आवश्यक है।",
                },
                {
                    'heading': f"{topic} का व्यावहारिक उपयोग और प्रभाव",
                    'claim_type': 'SYMBOLIC_INTERPRETATION' if knowledge.get('is_mythology') else 'UNVERIFIED_CLAIM',
                    'explanation': f"दैनिक जीवन और संबंधित क्षेत्र में {topic} के वास्तविक अनुप्रयोग तथा इसकी सीमाओं को संतुलित दृष्टिकोण से समझना महत्वपूर्ण है।",
                },
            ]
        return [
            {
                'heading': f"Core Definition of {topic}",
                'claim_type': 'UNVERIFIED_CLAIM',
                'explanation': f"At its foundation, {topic} addresses a specific problem space by organizing core concepts into measurable steps.",
            },
            {
                'heading': f"Practical Implications of {topic}",
                'claim_type': 'UNVERIFIED_CLAIM',
                'explanation': f"Evaluating {topic} requires separating verifiable mechanisms from unconfirmed claims before applying it in production.",
            },
            {
                'heading': f"Common Misconceptions Around {topic}",
                'claim_type': 'UNVERIFIED_CLAIM',
                'explanation': f"Many discussions overlook key trade-offs in {topic}; verifying primary documentation prevents costly mistakes.",
            },
        ]

    def generate(self, prompt: str, system_prompt: Optional[str] = None, **kwargs) -> Dict[str, Any]:
        start = time.perf_counter()
        topic = self._extract_topic(prompt)
        is_hindi = self._is_hindi(prompt, system_prompt)
        sys_str = system_prompt or ''

        if kwargs.get('format') == 'json' or 'JSON' in sys_str:
            from apps.research.services.knowledge_service import TopicKnowledgeService
            ks = TopicKnowledgeService()

            if 'ResearchReport' in sys_str:
                knowledge = ks.gather_topic_research(topic, language='hi' if is_hindi else 'en')
                is_myth = knowledge.get('is_mythology', False)
                category = (
                    "भारतीय संस्कृति एवं पौराणिक मान्यताएँ" if (is_hindi and is_myth)
                    else ("शैक्षिक एवं सामान्य ज्ञान" if is_hindi else ("Mythology & Culture" if is_myth else "Technology & Education"))
                )
                sources_list = []
                for s in knowledge.get('sources', []):
                    sources_list.append({
                        "title": s.get('title', topic),
                        "channel_title": s.get('channel_title', 'Public Reference'),
                        "view_count": s.get('view_count', 0),
                        "url": s.get('url', ''),
                        "relevance_score": s.get('relevance_score', 0.85),
                        "source_type": s.get('source_type', 'OFFLINE_UNVERIFIED'),
                        "retrieval_date": s.get('retrieval_date'),
                        "supporting_claims": s.get('supporting_claims', []),
                        "is_verified_source": s.get('is_verified_source', False),
                    })

                insights = [cn['claim'] for cn in knowledge.get('claim_notes', [])[:4]]
                if not insights:
                    insights = [
                        f"'{topic}' विषय पर स्पष्ट, तथ्यात्मक और संदर्भ-आधारित जानकारी प्रस्तुत करना आवश्यक है।" if is_hindi
                        else f"Audience seeks clear, grounded explanations for '{topic}' without fluff."
                    ]

                mock_json = {
                    "primary_topic": topic,
                    "category": category,
                    "target_audience": (
                        f"हिंदी भाषी दर्शक जो '{topic}' के बारे में प्रामाणिक और सरल जानकारी चाहते हैं"
                        if is_hindi else f"Viewers seeking structured, accurate insights on {topic}"
                    ),
                    "sources_analyzed": sources_list,
                    "core_insights": insights,
                    "claim_notes": knowledge.get('claim_notes', [])[:8],
                    "unverified_warnings": knowledge.get('unverified_warnings', []),
                    "is_verified_research": knowledge.get('is_verified_research', False),
                    "provenance": "FALLBACK_SIMULATED",
                }

            elif 'TopicAngles' in sys_str or 'TopicAngle' in sys_str:
                is_myth = ks.is_mythology_or_religious(topic)
                if is_hindi:
                    mock_json = {
                        "angles": [
                            {
                                "angle_title": f"{topic}: प्रत्येक प्रतीक और मान्यता का स्पष्ट अर्थ",
                                "hook_concept": f"क्या आप {topic} के पीछे छिपे वास्तविक सांस्कृतिक और दार्शनिक अर्थ को जानते हैं?",
                                "relevance_score": 0.96,
                                "why_it_works": "बिना किसी अनावश्यक अतिशयोक्ति के सीधे विषय के मुख्य बिंदुओं की व्याख्या करता है।"
                            },
                            {
                                "angle_title": f"{topic} — पौराणिक कथाएँ बनाम प्रतीकात्मक दर्शन",
                                "hook_concept": f"{topic} में कौन-सी बात परंपरागत विश्वास है और किसका दार्शनिक महत्व है?",
                                "relevance_score": 0.92,
                                "why_it_works": "कथा, परंपरा और प्रतीकात्मक व्याख्या के बीच स्पष्ट अंतर बताता है।"
                            }
                        ]
                    } if is_myth else {
                        "angles": [
                            {
                                "angle_title": f"{topic}: मुख्य तथ्य और व्यावहारिक समझ",
                                "hook_concept": f"{topic} को सरल और सटीक उदाहरणों के साथ कैसे समझें?",
                                "relevance_score": 0.93,
                                "why_it_works": "सीधे विषय-केंद्रित और उपयोगी जानकारी प्रदान करता है।"
                            },
                            {
                                "angle_title": f"{topic} से जुड़े महत्वपूर्ण प्रश्न और उनके उत्तर",
                                "hook_concept": f"{topic} के बारे में सबसे महत्वपूर्ण बातें जो हर दर्शक को जाननी चाहिए।",
                                "relevance_score": 0.89,
                                "why_it_works": "जिज्ञासा और स्पष्ट तथ्यात्मक संरचना का संतुलन बनाता है।"
                            }
                        ]
                    }
                else:
                    mock_json = {
                        "angles": [
                            {
                                "angle_title": f"{topic}: Core Principles & Practical Breakdown",
                                "hook_concept": f"What actually makes {topic} work—and where do common explanations fall short?",
                                "relevance_score": 0.94,
                                "why_it_works": "Focuses directly on substance over vague hype."
                            },
                            {
                                "angle_title": f"Step-by-Step Guide to Understanding {topic}",
                                "hook_concept": f"Three verifiable facts about {topic} explained clearly.",
                                "relevance_score": 0.90,
                                "why_it_works": "Clear, structured retention arc."
                            }
                        ]
                    }

            elif 'ContentIdeaList' in sys_str:
                req_n = ks.extract_requested_point_count(topic)
                if is_hindi:
                    shorts_title = f"{topic}" if len(topic) <= 75 else f"{topic[:70]}..."
                    long_title = f"{topic}: सम्पूर्ण संदर्भ और विस्तृत व्याख्या"
                    mock_json = {
                        "ideas": [
                            {
                                "title": shorts_title,
                                "format": "SHORTS",
                                "audience_profile": "त्वरित और सटीक ज्ञान चाहने वाले हिंदी दर्शक",
                                "content_angle": f"{req_n or 3} स्पष्ट और संक्षिप्त बिंदुओं में मुख्य अर्थ की व्याख्या",
                                "hook": f"क्या आप {topic} के पीछे छिपे वास्तविक अर्थ को जानते हैं? आइए जानते हैं।",
                                "estimated_duration_sec": 55,
                                "rationale": "कम समय में प्रत्येक बिंदु की स्पष्ट और सटीक प्रस्तुति।"
                            },
                            {
                                "title": long_title,
                                "format": "LONG_FORM",
                                "audience_profile": "गहन संदर्भ और पौराणिक या तथ्यात्मक पृष्ठभूमि जानने के इच्छुक दर्शक",
                                "content_angle": "प्रत्येक बिंदु का अध्याय-वार और संदर्भ-आधारित विश्लेषण",
                                "hook": f"आज के इस विस्तृत वीडियो में हम {topic} के हर पहलू को प्रमाणिक संदर्भों के साथ समझेंगे।",
                                "estimated_duration_sec": 360,
                                "rationale": "लॉन्ग-फॉर्म दर्शकों के लिए गहन और संतुलित जानकारी।"
                            }
                        ]
                    }
                else:
                    mock_json = {
                        "ideas": [
                            {
                                "title": f"{topic}: Key Points Explained Clearly",
                                "format": "SHORTS",
                                "audience_profile": f"Viewers looking for concise, accurate insights on {topic}",
                                "content_angle": "Focused multi-point breakdown with clear examples",
                                "hook": f"Let's unpack the real facts behind {topic} in under a minute.",
                                "estimated_duration_sec": 55,
                                "rationale": "High retention through dense, zero-filler points."
                            },
                            {
                                "title": f"{topic}: Complete Analysis & Evidence Review",
                                "format": "LONG_FORM",
                                "audience_profile": f"Deep-dive learners researching {topic}",
                                "content_angle": "Structured chapters with explicit source notes",
                                "hook": f"Here is the complete, source-backed breakdown of {topic}.",
                                "estimated_duration_sec": 420,
                                "rationale": "High watch time for comprehensive tutorials and explainers."
                            }
                        ]
                    }

            elif 'ScriptOutput' in sys_str:
                from apps.ai_engine.services.quality_gate import estimate_spoken_duration
                fmt_match = re.search(r"Target Format:\s*(SHORTS|LONG_FORM)", prompt, re.IGNORECASE)
                if fmt_match:
                    fmt = fmt_match.group(1).upper()
                else:
                    fmt = "SHORTS" if "SHORTS" in prompt.upper() else "LONG_FORM"

                points = self._extract_factual_points_from_prompt(prompt)
                knowledge = ks.gather_topic_research(topic, language='hi' if is_hindi else 'en')
                if not points:
                    points = self._build_general_points(topic, knowledge, is_hindi)
                else:
                    ref_short_map = {
                        rp['heading']: rp.get('short_explanation', '')
                        for rp in knowledge.get('reference_points', [])
                        if rp.get('short_explanation')
                    }
                    for pt in points:
                        if pt['heading'] in ref_short_map:
                            pt['short_explanation'] = ref_short_map[pt['heading']]

                is_myth = knowledge.get('is_mythology', False)
                lang_code = 'hi' if is_hindi else 'en'
                is_shorts_mode = (fmt == 'SHORTS')

                if is_hindi:
                    if is_shorts_mode:
                        hook_text = f"क्या आप {topic} जानते हैं?"
                        intro_text = ""
                        cta_text = "लाइक करें और चैनल सब्सक्राइब करें।"
                    else:
                        hook_text = f"क्या आप {topic} को विस्तार से जानते हैं?" if "अर्थ" in topic else f"क्या आप {topic} के पीछे छिपे वास्तविक अर्थ को जानते हैं?"
                        intro_text = (
                            "आइए पौराणिक परंपरा और प्रतीकात्मक मान्यताओं के संदर्भ में इन्हें समझते हैं।"
                            if is_myth else f"आइए {topic} से जुड़े मुख्य तथ्यों को क्रम से समझते हैं।"
                        )
                        cta_text = "अगर यह जानकारी उपयोगी लगी, तो वीडियो को लाइक करें और चैनल को सब्सक्राइब करें।"
                    storyline_text = f"{topic} के मुख्य बिंदुओं, संदर्भों और उनके वास्तविक अर्थ की क्रमबद्ध प्रस्तुति।"
                else:
                    if is_shorts_mode:
                        hook_text = f"Here is what actually matters about {topic}!"
                        intro_text = ""
                        cta_text = "Like and subscribe for more verified insights."
                    else:
                        hook_text = f"Have you ever wondered what actually drives {topic}?"
                        intro_text = f"Let's break down the essential facts and context behind {topic} without unnecessary filler."
                        cta_text = "If you found this breakdown informative, like this video and subscribe for more verified insights."
                    storyline_text = f"Structured multi-point explanation of {topic} with clear context."

                def _condense_for_shorts(exp_text: str) -> str:
                    clean = exp_text.strip()
                    first = re.split(r'[।.]', clean)[0].strip()
                    words = first.split()
                    if len(words) > 15:
                        clauses = re.split(r',\s*(?:जिससे|जो|और)\s+', first)
                        if clauses and len(clauses[0].split()) >= 8:
                            first = clauses[0].strip()
                    end_mark = '।' if is_hindi else '.'
                    return first if first.endswith(('।', '.', '!', '?')) else f"{first}{end_mark}"

                structured_points = []
                scenes = []
                scene1_narr = f"{hook_text} {intro_text}".strip() if intro_text else hook_text
                scene1_dur = max(estimate_spoken_duration(scene1_narr, lang_code)['estimated_duration_sec'], 4 if is_shorts_mode else 6)
                scenes.append({
                    "scene_number": 1,
                    "visual_cue": f"मुख्य शीर्षक कार्ड एवं विषय से संबंधित पृष्ठभूमि चित्रण: {topic}" if is_hindi else f"Title slate & contextual visual for {topic}",
                    "narration": scene1_narr,
                    "estimated_duration_sec": scene1_dur,
                    "transition": "CROSSFADE",
                    "visual_generation_prompt": f"Calm respectful cultural illustration representing {topic}, high-contrast readable typography slate" if is_hindi else f"Clean editorial motion card introducing {topic}",
                    "sfx_suggestion": "Soft ambient chime"
                })

                narration_paragraphs = [hook_text] + ([intro_text] if intro_text else [])
                for idx, pt in enumerate(points, start=1):
                    heading = pt['heading']
                    full_explanation = pt['explanation']
                    if is_shorts_mode:
                        explanation = pt.get('short_explanation') or _condense_for_shorts(full_explanation)
                    else:
                        explanation = full_explanation
                    ctype = pt.get('claim_type', 'FACTUAL_VERIFIED')
                    structured_points.append({
                        "point_number": idx,
                        "heading": heading,
                        "explanation": explanation,
                        "claim_type": ctype,
                    })
                    point_narr = f"{idx}. {heading}: {explanation}" if is_shorts_mode else f"{idx}. {heading} — {explanation}"
                    narration_paragraphs.append(point_narr)
                    est_pt_dur = max(estimate_spoken_duration(point_narr, lang_code)['estimated_duration_sec'], 5 if is_shorts_mode else 7)
                    scenes.append({
                        "scene_number": idx + 1,
                        "visual_cue": f"बिंदु {idx}: '{heading}' का प्रतीकात्मक या विषयगत चित्रण एवं मुख्य कीवर्ड।" if is_hindi else f"Point {idx}: Diagram or visual card illustrating '{heading}'.",
                        "narration": point_narr,
                        "estimated_duration_sec": est_pt_dur,
                        "transition": "SLIDE_LEFT",
                        "visual_generation_prompt": f"Editorial illustration highlighting {heading}, clear visual focal point, no overlaid English clutter",
                        "sfx_suggestion": "Subtle transition whoosh"
                    })

                cta_dur = max(estimate_spoken_duration(cta_text, lang_code)['estimated_duration_sec'], 3 if is_shorts_mode else 6)
                scenes.append({
                    "scene_number": len(scenes) + 1,
                    "visual_cue": "सारांश कार्ड एवं सब्सक्राइब कॉल-टू-एक्शन आइकन।" if is_hindi else "Summary card with clean Subscribe CTA overlay.",
                    "narration": cta_text,
                    "estimated_duration_sec": cta_dur,
                    "transition": "FADE_OUT",
                    "visual_generation_prompt": "Clean outro card with subtle subscribe icon and key takeaway text",
                    "sfx_suggestion": "Soft outro tone"
                })
                narration_paragraphs.append(cta_text)
                full_text = "\n\n".join(narration_paragraphs)

                dur_stats = estimate_spoken_duration(full_text, lang_code)
                total_scene_dur = max(dur_stats['estimated_duration_sec'], sum(s['estimated_duration_sec'] for s in scenes))
                # Use speech-rate-grounded spoken duration as authoritative timing unless scenes add substantial buffer
                authoritative_dur = dur_stats['estimated_duration_sec']
                rec_note = None
                effective_format = fmt
                if fmt == 'SHORTS' and authoritative_dur > 65:
                    effective_format = 'LONG_FORM'
                    rec_note = f"Promoted from SHORTS to LONG_FORM (~{authoritative_dur}s, {dur_stats['word_count']} words) to preserve all {len(structured_points)} explanations cleanly without unnatural rush."

                has_wiki = bool(knowledge.get('is_verified_research'))
                has_curated = bool(knowledge.get('reference_points'))
                if has_wiki and has_curated:
                    grounding_mode = "LIVE_WIKIPEDIA_AND_CURATED_REF"
                    fallback_prov = "FALLBACK_GROUNDED"
                elif has_wiki:
                    grounding_mode = "LIVE_WIKIPEDIA"
                    fallback_prov = "FALLBACK_GROUNDED"
                elif has_curated:
                    grounding_mode = "CURATED_OFFLINE_REF"
                    fallback_prov = "FALLBACK_GROUNDED"
                else:
                    grounding_mode = "HEURISTIC_UNGROUNDED"
                    fallback_prov = "FALLBACK_SIMULATED"

                pron_notes = []
                if is_hindi and is_myth:
                    pron_notes = [
                        "पौराणिक (Pau-raa-nik) — स्पष्ट उच्चारण रखें",
                        "नीलकंठ (Neel-kanth) — 'कं' पर हल्का अनुस्वार",
                        "त्रिशूल (Tri-shool) — दीर्घ 'ऊ' पर बल",
                        "जटाओं (Ja-taa-on) — स्वाभाविक विराम के साथ",
                    ]

                mock_json = {
                    "title": topic,
                    "language": lang_code,
                    "format": effective_format,
                    "hook": hook_text,
                    "storyline": storyline_text,
                    "content_points": structured_points,
                    "scenes": scenes,
                    "call_to_action": cta_text,
                    "full_script_text": full_text,
                    "estimated_duration_sec": authoritative_dur,
                    "word_count": dur_stats['word_count'],
                    "music_mood": "Calm meditative tanpura & flute ambient pad" if (is_hindi and is_myth) else "Subtle lo-fi documentary ambient",
                    "pronunciation_notes": pron_notes,
                    "recommended_duration_note": rec_note,
                    "provenance": fallback_prov,
                    "generation_metadata": {
                        "provider": "FallbackAIProvider",
                        "model": self.model_name,
                        "grounding_mode": grounding_mode,
                        "retrieved_source_urls": [s.get('url', '') for s in knowledge.get('sources', []) if s.get('url')],
                        "speech_rate_wps": dur_stats.get('speech_rate_wps'),
                        "word_count": dur_stats['word_count'],
                        "scene_duration_sum_sec": sum(s['estimated_duration_sec'] for s in scenes),
                        "target_format_requested": fmt,
                    },
                }

            elif 'QualityReviewResult' in sys_str:
                gate_failed = "Gate Result: FAILED" in prompt
                gate_issues = ""
                m_iss = re.search(r"Gate Issues:\s*([^\n]+)", prompt)
                if m_iss:
                    gate_issues = m_iss.group(1).strip()

                mock_json = {
                    "passed": not gate_failed,
                    "compliance_score": 0.40 if gate_failed else 0.90,
                    "score_100": 40 if gate_failed else 90,
                    "score_breakdown": {},
                    "defect_flags": [] if not gate_failed else ["DETERMINISTIC_GATE_FAILED"],
                    "rejection_reasons": [gate_issues] if gate_failed and gate_issues != "None" else [],
                    "human_approval_required": True,
                    "notes": f"Quality gate flagged issues: {gate_issues}" if gate_failed else f"Script on '{topic}' passed deterministic safety and quality evaluation. Human sign-off required.",
                    "revision_suggestions": gate_issues if gate_failed else None,
                    "review_provenance": "FALLBACK_WITH_DETERMINISTIC_GATE",
                }
            else:
                mock_json = {"status": "success", "content": f"Fallback generation for {topic}"}
            response_text = json.dumps(mock_json, ensure_ascii=False)
        else:
            response_text = f"[FALLBACK MODE]\nResponse for topic '{topic}': {prompt[:100]}"

        latency = round((time.perf_counter() - start) * 1000, 2)
        return {
            'text': response_text,
            'model': self.model_name,
            'latency_ms': latency,
            'tokens_used': 0,
            'is_real_ai': False,
            'is_simulated': True,
            'provider': 'fallback_simulated'
        }

    def chat(self, messages: List[Dict[str, str]], **kwargs) -> Dict[str, Any]:
        return self.generate(messages[-1].get('content', ''), **kwargs)
