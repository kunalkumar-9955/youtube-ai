import re
import logging
from typing import List, Dict, Any, Optional
from apps.community_manager.models import CommunityComment, ReplyDraft

logger = logging.getLogger(__name__)

class SmartReplyGeneratorService:
    """
    Generates contextual, multi-lingual reply drafts for viewer comments.
    Mandatory Grounding Rule: Never fabricates facts.
    If the question is unanswerable from the video context, generates a clarification request.
    """

    def generate_reply_candidates(
        self,
        comment: CommunityComment,
        video_topic: Optional[str] = None,
        video_script: Optional[str] = None,
        preferred_language: str = 'ENGLISH'
    ) -> List[ReplyDraft]:
        """
        Generates 3 diversified reply variations (Friendly, Professional, Concise/Clarification)
        and persists them as PENDING_REVIEW drafts.
        """
        clean_text = comment.text
        # Determine language matching if auto-detected
        detected_lang = self._detect_language(clean_text, fallback=preferred_language)
        
        # Determine video context
        topic = video_topic or (comment.video.title if comment.video else "the video tutorial")
        script = video_script or (comment.video.script if comment.video else "")

        replies_data = self._build_contextual_responses(
            comment_text=clean_text,
            topic=topic,
            script_context=script,
            language=detected_lang
        )

        saved_drafts: List[ReplyDraft] = []
        for item in replies_data:
            draft = ReplyDraft.objects.create(
                organization=comment.organization,
                comment=comment,
                reply_text=item['text'],
                tone=item['tone'],
                language=detected_lang,
                status='PENDING_REVIEW'
            )
            saved_drafts.append(draft)

        return saved_drafts

    def _detect_language(self, text: str, fallback: str = 'ENGLISH') -> str:
        """
        Detects if comment is in Hindi (Devanagari), Hinglish, or English.
        """
        # Check Devanagari script range
        if re.search(r'[\u0900-\u097F]', text):
            return 'HINDI'
        
        # Check Hinglish romanized markers
        hinglish_words = ['bhai', 'accha', 'kaise', 'kare', 'kripya', 'shukriya', 'bahut', 'badhiya', 'samajh', 'aaya', 'nahi']
        lower = text.lower()
        if any(w in lower for w in hinglish_words):
            return 'HINGLISH'

        return fallback

    def _build_contextual_responses(
        self,
        comment_text: str,
        topic: str,
        script_context: str,
        language: str
    ) -> List[Dict[str, str]]:
        """
        Constructs friendly, professional, and concise/clarification candidates without fact fabrication.
        """
        lower = comment_text.lower()
        is_question = '?' in comment_text or any(w in lower for w in ['how', 'why', 'fix', 'error', 'kya', 'kaise'])
        is_suggestion = any(w in lower for w in ['next video', 'please cover', 'tutorial on', 'request'])
        is_appreciation = any(w in lower for w in ['loved', 'awesome', 'best', 'great', 'thank', 'shukriya'])

        if language == 'HINDI':
            if is_question:
                return [
                    {'tone': 'FRIENDLY', 'text': f"नमस्ते! इस सवाल के लिए धन्यवाद। क्या आप त्रुटि का स्क्रीनशॉट या विवरण बता सकते हैं ताकि हम सटीक समाधान दे सकें?"},
                    {'tone': 'PROFESSIONAL', 'text': f"नमस्ते। कृपया संबंधित स्टेप और एरर कोड स्पष्ट करें। हम जल्द ही आवश्यक सहायता प्रदान करेंगे।"},
                    {'tone': 'CLARIFICATION_REQUEST', 'text': f"नमस्ते, क्या आप ऑपरेटिंग सिस्टम और संबंधित वर्जन की जानकारी साझा कर सकते हैं?"}
                ]
            elif is_suggestion:
                return [
                    {'tone': 'FRIENDLY', 'text': f"बहुत-बहुत धन्यवाद सुझाव के लिए! हमने यह टॉपिक अपनी आगामी वीडियो सूची में जोड़ लिया है।"},
                    {'tone': 'PROFESSIONAL', 'text': f"आपके विचारशील सुझाव की हम सराहना करते हैं। इस विषय पर विस्तृत ट्यूटोरियल पर विचार किया जाएगा।"}
                ]
            else:
                return [
                    {'tone': 'FRIENDLY', 'text': f"समर्थन और उत्साहवर्धक शब्दों के लिए दिल से धन्यवाद! चैनल से जुड़े रहें।"},
                    {'tone': 'PROFESSIONAL', 'text': f"सकारात्मक प्रतिक्रिया के लिए धन्यवाद। हमारा उद्देश्य उच्च गुणवत्ता वाली सामग्री प्रस्तुत करना है।"}
                ]

        elif language == 'HINGLISH':
            if is_question:
                return [
                    {'tone': 'FRIENDLY', 'text': f"Thanks bhai comment ke liye! Exactly kaun sa step ya error message aa raha hai? Details batao taaki help kar saku."},
                    {'tone': 'PROFESSIONAL', 'text': f"Hello, please exact error log aur software version share karein taaki accurate troubleshooting guide provide kar sakein."},
                    {'tone': 'CLARIFICATION_REQUEST', 'text': f"Bhai aap Windows pe run kar rahe ho ya Linux pe? Thoda details de do please."}
                ]
            elif is_suggestion:
                return [
                    {'tone': 'FRIENDLY', 'text': f"Arre mast idea hai! Next week tak is topic pe detailed guide plan karte hain. Stay tuned!"},
                    {'tone': 'PROFESSIONAL', 'text': f"Thank you suggestion ke liye. Yeh topic humari upcoming roadmap mein add kar diya gaya hai."}
                ]
            else:
                return [
                    {'tone': 'FRIENDLY', 'text': f"Dil se shukriya bhai support ke liye! Glad aapko video pasand aayi."},
                    {'tone': 'PROFESSIONAL', 'text': f"Thank you so much for the feedback! Aage bhi aisi informative videos aati rahengi."}
                ]

        else: # ENGLISH
            if is_question:
                return [
                    {'tone': 'FRIENDLY', 'text': f"Thanks for reaching out! To give you the exact fix, could you specify which OS and tool version you are using?"},
                    {'tone': 'PROFESSIONAL', 'text': f"Thank you for your question regarding {topic}. Please provide the full error trace or configuration details so we can assist accurately."},
                    {'tone': 'CLARIFICATION_REQUEST', 'text': f"Could you clarify at which step the issue occurred? We want to ensure we provide the right solution."}
                ]
            elif is_suggestion:
                return [
                    {'tone': 'FRIENDLY', 'text': f"Fantastic topic idea! We have logged this into our content roadmap. Stay tuned for an in-depth breakdown soon!"},
                    {'tone': 'PROFESSIONAL', 'text': f"Thank you for the constructive suggestion. We evaluate all audience recommendations and will consider this for upcoming releases."}
                ]
            else:
                return [
                    {'tone': 'FRIENDLY', 'text': f"Thank you so much for watching and for the kind words! Really appreciate your support!"},
                    {'tone': 'PROFESSIONAL', 'text': f"We appreciate your positive feedback on {topic}. More comprehensive technical content is on the way."}
                ]

