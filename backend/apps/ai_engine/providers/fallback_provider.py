import json
import re
import time
from typing import Any, Dict, List, Optional
from .base import BaseAIProvider

class FallbackAIProvider(BaseAIProvider):
    """
    Local zero-network fallback provider.
    Ensures that development and automated tests run seamlessly without crashing
    even when the local Ollama daemon is starting, downloading, or in standby.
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
            'warning': 'Ollama service is offline on 127.0.0.1:11434. Real LLM inference is not active. Using deterministic heuristic simulation.',
        }

    def _extract_topic(self, prompt: str) -> str:
        m = re.search(r"विषय\s*\(Topic\):\s*([^\n\r]+)", prompt, re.IGNORECASE)
        if m:
            return m.group(1).strip()
        m = re.search(r"वीडियो\s*शीर्षक\s*\(Title\):\s*([^\n\r]+)", prompt, re.IGNORECASE)
        if m:
            return m.group(1).strip()
        m = re.search(r"Script\s*Title:\s*([^\n\r]+)", prompt, re.IGNORECASE)
        if m:
            return m.group(1).strip()
        m = re.search(r"topic\s*['\"]([^'\"]+)['\"]", prompt, re.IGNORECASE)
        if m:
            return m.group(1).strip()
        m = re.search(r"Topic:\s*([^\n\r]+)", prompt, re.IGNORECASE)
        if m:
            return m.group(1).strip()
        m = re.search(r"Idea Title:\s*([^\n\r]+)", prompt, re.IGNORECASE)
        if m:
            return m.group(1).strip()
        return "YouTube Growth Strategy"

    def _is_hindi(self, prompt: str, system_prompt: Optional[str] = None) -> bool:
        if "Language: hi" in prompt or "language: hi" in prompt.lower():
            return True
        if "Hindi" in (system_prompt or '') or "Hindi" in prompt:
            return True
        return any('\u0900' <= char <= '\u097f' for char in prompt)

    def generate(self, prompt: str, system_prompt: Optional[str] = None, **kwargs) -> Dict[str, Any]:
        start = time.perf_counter()
        topic = self._extract_topic(prompt)
        is_hindi = self._is_hindi(prompt, system_prompt)

        # Check if structured JSON was requested
        if kwargs.get('format') == 'json' or 'JSON' in (system_prompt or ''):
            if 'ResearchReport' in (system_prompt or ''):
                mock_json = {
                    "primary_topic": topic,
                    "category": "पौराणिक मान्यताएँ एवं सनातन ज्ञान" if is_hindi else "Education & Technology",
                    "target_audience": "हिंदी भाषी दर्शक, सनातन धर्म एवं पौराणिक रहस्यों में रुचि रखने वाले लोग" if is_hindi else f"Viewers interested in {topic}",
                    "sources_analyzed": [
                        {
                            "title": f"Complete Guide: {topic}" if not is_hindi else f"{topic} — सम्पूर्ण प्रामाणिक विश्लेषण",
                            "channel_title": "सनातन दिव्य ज्ञान" if is_hindi else "TubePilot Masterclass",
                            "view_count": 45000,
                            "url": "https://youtube.com/watch?v=sample1",
                            "relevance_score": 0.95
                        }
                    ],
                    "core_insights": [
                        f"'{topic}' विषय पर दर्शक प्रामाणिक संदर्भ और गहन विश्लेषण जानने में गहरी रुचि रखते हैं।" if is_hindi else f"High audience retention and engagement for structured breakdowns of '{topic}'.",
                        "प्रथम 5 सेकंड का रहस्यमयी हुक दर्शकों का रिटेंशन 50% से अधिक बढ़ा देता है।" if is_hindi else "Opening 5-second hook increases average watch time by over 50%."
                    ]
                }
            elif 'TopicAngle' in (system_prompt or '') or 'Topic' in (system_prompt or ''):
                mock_json = {
                    "angles": [
                        {
                            "angle_title": f"{topic}: 5 अनसुलझे रहस्य और सच" if is_hindi else f"The Hidden Architecture of {topic}",
                            "hook_concept": f"क्या आप जानते हैं कि {topic} के पीछे का वास्तविक रहस्य क्या है?" if is_hindi else f"Why most creators fail with {topic} and the exact framework to fix it.",
                            "relevance_score": 0.96,
                            "why_it_works": "सीधे दर्शकों की जिज्ञासा और आस्था को जोड़ता है।" if is_hindi else "Directly attacks viewer misconceptions with high retention."
                        },
                        {
                            "angle_title": f"{topic}: पौराणिक कथाओं का वैज्ञानिक और दार्शनिक अर्थ" if is_hindi else f"Step-by-Step Breakdown: Mastering {topic}",
                            "hook_concept": f"सदियों पुरानी मान्यताओं के पीछे छुपा गहरा विज्ञान जो हर किसी को जानना चाहिए।" if is_hindi else f"Actionable workflow for {topic} without recurring cloud costs.",
                            "relevance_score": 0.91,
                            "why_it_works": "विश्वसनीयता और ज्ञानवर्धक दृष्टिकोण प्रस्तुत करता है।" if is_hindi else "Builds immediate authority and audience trust."
                        }
                    ]
                }
            elif 'ContentIdeaList' in (system_prompt or ''):
                mock_json = {
                    "ideas": [
                        {
                            "title": f"{topic} (विस्तृत विश्लेषण)" if is_hindi else f"The Complete Blueprint for {topic}",
                            "format": "LONG_FORM",
                            "audience_profile": "गहन ज्ञान और प्रामाणिक व्याख्या चाहने वाले दर्शक" if is_hindi else f"Target audience actively searching for {topic}",
                            "content_angle": "प्रामाणिक शास्त्रों एवं संदर्भों पर आधारित विश्लेषण" if is_hindi else "Comprehensive end-to-end breakdown",
                            "hook": f"आज हम उजागर करेंगे {topic} से जुड़े वो रहस्य जो बहुत कम लोग जानते हैं।" if is_hindi else f"Everything you need to know about {topic} in one concise guide.",
                            "estimated_duration_sec": 720,
                            "rationale": "उच्च खोज रुचि और दर्शकों का गहरा जुड़ाव।" if is_hindi else f"High search volume and high engagement potential for {topic}."
                        },
                        {
                            "title": f"{topic} — 60 सेकंड में जानें 3 मुख्य बातें" if is_hindi else f"3 Key Insights on {topic} (Shorts)",
                            "format": "SHORTS",
                            "audience_profile": "त्वरित और रोचक ज्ञान चाहने वाले दर्शक" if is_hindi else "Fast-paced mobile viewers",
                            "content_angle": "तीव्र गति और रहस्यमयी तथ्यों पर आधारित शॉर्ट्स" if is_hindi else "Fast-paced 60-second summary",
                            "hook": f"सिर्फ 60 सेकंड में जानिए {topic} का सबसे बड़ा रहस्य!" if is_hindi else f"Did you know this fascinating fact about {topic}?",
                            "estimated_duration_sec": 55,
                            "rationale": "शॉर्ट्स फीड में अत्यधिक वायरल होने की क्षमता।" if is_hindi else "High viral engagement on short-form feeds."
                        }
                    ]
                }
            elif 'ScriptOutput' in (system_prompt or ''):
                if is_hindi:
                    hook_text = f"क्या आप जानते हैं कि {topic} के पीछे का वास्तविक और गहरा पौराणिक रहस्य क्या है?"
                    storyline_text = f"{topic} के प्राचीन संदर्भ, आध्यात्मिक प्रतीक और लोक मान्यताओं का प्रामाणिक विश्लेषण।"
                    scene1_narr = f"हर हर महादेव। सनातन धर्म में {topic} केवल कथाएँ नहीं हैं, बल्कि इनके पीछे छुपा है सृष्टि और जीवन का शाश्वत दर्शन।"
                    scene2_narr = "पौराणिक ग्रंथों और मान्यताओं के अनुसार, इन रहस्यों को समझकर हम भारतीय संस्कृति के मूल तत्व और भक्ति मार्ग को आत्मसात कर सकते हैं।"
                    cta_text = "यदि आपको यह आध्यात्मिक विश्लेषण पसंद आया, तो वीडियो को लाइक करें, कमेंट में हर हर महादेव लिखें और चैनल को सब्सक्राइब करें।"
                    full_text = (
                        f"{hook_text}\n\n"
                        f"{scene1_narr}\n\n"
                        f"{scene2_narr}\n\n"
                        f"{cta_text}"
                    )
                else:
                    hook_text = f"Why {topic} matters more than ever in 2026."
                    storyline_text = f"A structured journey unpacking the core principles of {topic}."
                    scene1_narr = f"Welcome back. Today we are diving deep into {topic}."
                    scene2_narr = f"Understanding the key elements of {topic} is critical for real results."
                    cta_text = "Subscribe for more deep dives and leave your thoughts below."
                    full_text = (
                        f"{hook_text}\n\n"
                        f"{scene1_narr}\n\n"
                        f"{scene2_narr}\n\n"
                        f"{cta_text}"
                    )

                mock_json = {
                    "title": topic,
                    "language": "hi" if is_hindi else "en",
                    "format": "SHORTS" if "Shorts" in prompt else "LONG_FORM",
                    "hook": hook_text,
                    "storyline": storyline_text,
                    "scenes": [
                        {
                            "scene_number": 1,
                            "visual_cue": "दिव्य पृष्ठभूमि और पवित्र प्रतीकों का दृश्य।" if is_hindi else "Opening cinematic visual cue.",
                            "narration": scene1_narr,
                            "estimated_duration_sec": 15
                        },
                        {
                            "scene_number": 2,
                            "visual_cue": "प्राचीन शास्त्रों और ऐतिहासिक स्थलों का चित्रण।" if is_hindi else "Diagram highlighting core concepts.",
                            "narration": scene2_narr,
                            "estimated_duration_sec": 25
                        }
                    ],
                    "call_to_action": cta_text,
                    "full_script_text": full_text
                }
            elif 'QualityReviewResult' in (system_prompt or ''):
                mock_json = {
                    "passed": True,
                    "compliance_score": 0.98,
                    "human_approval_required": True,
                    "notes": f"Script on '{topic}' adheres to all safety rules. Clear hook and CTA. Ready for creator sign-off."
                }
            else:
                mock_json = {"status": "success", "content": f"Simulated generation for {topic}"}
            response_text = json.dumps(mock_json)
        else:
            response_text = f"[SIMULATED HEURISTIC - REAL OLLAMA OFFLINE]\nSimulated response for prompt: {prompt[:80]}"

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
