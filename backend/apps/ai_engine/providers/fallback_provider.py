import json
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

    def generate(self, prompt: str, system_prompt: Optional[str] = None, **kwargs) -> Dict[str, Any]:
        start = time.perf_counter()
        # Check if structured JSON was requested
        if kwargs.get('format') == 'json' or 'JSON' in (system_prompt or ''):
            if 'ResearchReport' in (system_prompt or ''):
                mock_json = {
                    "primary_topic": "AI Automation Strategies for Developers",
                    "category": "Technology & Coding",
                    "target_audience": "Software developers and automation engineers",
                    "sources_analyzed": [
                        {
                            "title": "Top 10 LangGraph Architecture Patterns",
                            "channel_title": "AI Masterclass",
                            "view_count": 45000,
                            "url": "https://youtube.com/watch?v=sample1",
                            "relevance_score": 0.95
                        }
                    ],
                    "core_insights": [
                        "Viewers prioritize modular state graphs over monolithic chains.",
                        "Step-by-step code demonstrations yield 60% higher retention."
                    ]
                }
            elif 'TopicAngle' in (system_prompt or '') or 'Topic' in (system_prompt or ''):
                mock_json = {
                    "angles": [
                        {
                            "angle_title": "The Zero-Dollar Autonomous Stack",
                            "hook_concept": "Why pay monthly SaaS bills when your local laptop can run the entire workflow?",
                            "relevance_score": 0.96,
                            "why_it_works": "Directly attacks subscription fatigue among creators."
                        },
                        {
                            "angle_title": "Architecture Breakdown: Human-in-the-Loop Safety",
                            "hook_concept": "Autonomous agents are useless if they publish hallucinations. Here is the fix.",
                            "relevance_score": 0.91,
                            "why_it_works": "Builds trust and demonstrates enterprise-grade reliability."
                        }
                    ]
                }
            elif 'ContentIdeaList' in (system_prompt or ''):
                mock_json = {
                    "ideas": [
                        {
                            "title": "Build Autonomous AI Agents with LangGraph (Zero Cost)",
                            "format": "LONG_FORM",
                            "audience_profile": "Python developers and technical founders",
                            "content_angle": "Full architecture breakdown without paying for OpenAI API credits",
                            "hook": "Stop paying thousands in cloud API fees. Here is how to run multi-agent workflows on your local laptop for ₹0.",
                            "estimated_duration_sec": 720,
                            "rationale": "High search interest in local-first AI and rising cost fatigue among indie developers."
                        },
                        {
                            "title": "3 Local AI Tools You Must Know (Hindi)",
                            "format": "SHORTS",
                            "audience_profile": "Students and aspiring developers",
                            "content_angle": "Fast paced 60-second tutorial in Hindi",
                            "hook": "Bina kisi paid subscription ke aap apne laptop par ye 3 powerful AI models chala sakte hain!",
                            "estimated_duration_sec": 55,
                            "rationale": "Massive viral engagement for localized short-form AI tooling demos."
                        }
                    ]
                }
            elif 'ScriptOutput' in (system_prompt or ''):
                is_hindi = "Hindi" in (system_prompt or '') or "Hindi" in prompt or "language: hi" in prompt.lower()
                mock_json = {
                    "title": "Build Autonomous AI Agents with LangGraph (Zero Cost)" if not is_hindi else "Top 3 Free AI Tools for Students (Hindi)",
                    "language": "hi" if is_hindi else "en",
                    "format": "LONG_FORM",
                    "hook": "Stop paying thousands in cloud API fees. Here is how to run multi-agent workflows on your local laptop for ₹0.",
                    "storyline": "Follows the journey of replacing brittle monolithic scripts with a self-correcting multi-agent team.",
                    "scenes": [
                        {
                            "scene_number": 1,
                            "visual_cue": "Fast-paced terminal screen showing LangGraph nodes executing and passing state.",
                            "narration": "What if your AI coding agent could autonomously research YouTube trends, draft scripts, and review its own quality before asking for your approval? Today, we are building TubePilot AI." if not is_hindi else "क्या आप जानते हैं कि अपने कंप्यूटर पर बिना किसी खर्च के लोकल AI मॉडल्स चलाए जा सकते हैं?",
                            "estimated_duration_sec": 15
                        },
                        {
                            "scene_number": 2,
                            "visual_cue": "Architecture diagram highlighting multi-tenant isolation and PostgreSQL storage.",
                            "narration": "Notice the architecture. Every workspace has isolated data boundaries, and no video is ever published without explicit human sign-off." if not is_hindi else "यह मॉडल्स आपकी पढ़ाई और प्रोजेक्ट्स में बहुत मदद करेंगे।",
                            "estimated_duration_sec": 30
                        }
                    ],
                    "call_to_action": "Check the open-source repository link in the description to clone and deploy TubePilot AI on your own hardware." if not is_hindi else "चैनल को सब्सक्राइब करें और इस वीडियो को लाइक करें।",
                    "full_script_text": "Stop paying thousands in cloud API fees. Here is how to run multi-agent workflows on your local laptop for ₹0.\n\nWhat if your AI coding agent could autonomously research YouTube trends, draft scripts, and review its own quality before asking for your approval? Today, we are building TubePilot AI.\n\nNotice the architecture. Every workspace has isolated data boundaries, and no video is ever published without explicit human sign-off.\n\nCheck the open-source repository link in the description to clone and deploy TubePilot AI on your own hardware." if not is_hindi else "क्या आप जानते हैं कि अपने कंप्यूटर पर बिना किसी खर्च के लोकल AI मॉडल्स चलाए जा सकते हैं? यह मॉडल्स आपकी पढ़ाई और प्रोजेक्ट्स में बहुत मदद करेंगे। चैनल को सब्सक्राइब करें और इस वीडियो को लाइक करें।"
                }
            elif 'QualityReviewResult' in (system_prompt or ''):
                mock_json = {
                    "passed": True,
                    "compliance_score": 0.98,
                    "human_approval_required": True,
                    "notes": "Script adheres to all safety rules. Clear hook and CTA. Ready for creator sign-off."
                }
            else:
                mock_json = {"status": "success", "content": "Simulated local generation"}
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
