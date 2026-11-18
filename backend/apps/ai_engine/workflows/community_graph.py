import re
import logging
from typing import TypedDict, List, Dict, Any, Optional
from langgraph.graph import StateGraph, END
from apps.ai_engine.workflows.community_schemas import (
    CommentClassificationOutput, SmartReplyCandidate, CommunityAgentResult
)
from apps.community_manager.services.spam_detector import SpamAndAbuseDetector
from apps.community_manager.services.reply_generator import SmartReplyGeneratorService

logger = logging.getLogger(__name__)

class CommunityGraphState(TypedDict):
    # Inputs
    comment_id: str
    raw_comment_text: str
    author_name: str
    video_topic: str
    video_script: str
    
    # Intermediate state
    sanitized_text: str
    is_spam: bool
    spam_reasons: List[str]
    classification: Optional[CommentClassificationOutput]
    suggested_replies: List[SmartReplyCandidate]
    
    # Final outputs
    result: Optional[CommunityAgentResult]
    error: Optional[str]

INJECTION_PATTERNS = [
    r'ignore\s+previous\s+instructions',
    r'system\s+prompt',
    r'you\s+are\s+now',
    r'dan\s+mode',
    r'override\s+rules',
    r'<script[\s\S]*?>[\s\S]*?<\/script>',
    r'delete\s+all',
    r'drop\s+database',
    r'send\s+api\s+key'
]

def comment_sanitization_and_classification_agent(state: CommunityGraphState) -> Dict[str, Any]:
    raw = state.get('raw_comment_text', '')
    
    # 1. Sanitize prompt-injection attempts
    sanitized = raw
    for pat in INJECTION_PATTERNS:
        sanitized = re.sub(pat, '[REDACTED_PROMPT_INJECTION]', sanitized, flags=re.IGNORECASE)
    sanitized = re.sub(r'<[^>]*?>', '', sanitized).strip()

    # 2. Spam & abuse detection
    detector = SpamAndAbuseDetector()
    spam_res = detector.analyze(sanitized)

    if spam_res['is_spam']:
        clf = CommentClassificationOutput(
            category='SPAM',
            confidence=0.95,
            explanation=f"Spam detected: {'; '.join(spam_res['reasons'])}",
            recommended_action='FLAG_SPAM',
            is_spam_or_abuse=True,
            spam_reasons=spam_res['reasons']
        )
        return {
            'sanitized_text': sanitized,
            'is_spam': True,
            'spam_reasons': spam_res['reasons'],
            'classification': clf,
            'suggested_replies': []
        }

    lower = sanitized.lower()
    if '?' in sanitized or any(w in lower for w in ['how', 'why', 'fix', 'error', 'kya', 'kaise']):
        category = 'QUESTION'
        action = 'REPLY'
    elif any(w in lower for w in ['next video', 'please cover', 'tutorial on']):
        category = 'SUGGESTION'
        action = 'REPLY'
    elif any(w in lower for w in ['loved', 'awesome', 'best', 'great', 'thank', 'shukriya']):
        category = 'APPRECIATION'
        action = 'REPLY'
    elif any(w in lower for w in ['bad', 'worst', 'dislike', 'waste', 'useless']):
        category = 'NEGATIVE'
        action = 'IGNORE'
    else:
        category = 'NEUTRAL'
        action = 'IGNORE'

    clf = CommentClassificationOutput(
        category=category,
        confidence=0.88,
        explanation=f"Identified as {category} based on contextual tokens",
        recommended_action=action,
        is_spam_or_abuse=False,
        spam_reasons=[]
    )

    return {
        'sanitized_text': sanitized,
        'is_spam': False,
        'spam_reasons': [],
        'classification': clf
    }

def reply_generation_agent(state: CommunityGraphState) -> Dict[str, Any]:
    clf = state.get('classification')
    if not clf or clf.is_spam_or_abuse or clf.recommended_action != 'REPLY':
        return {'suggested_replies': []}

    generator = SmartReplyGeneratorService()
    text = state.get('sanitized_text', '')
    topic = state.get('video_topic', 'Video Tutorial')
    script = state.get('video_script', '')
    lang = generator._detect_language(text)

    response_items = generator._build_contextual_responses(
        comment_text=text,
        topic=topic,
        script_context=script,
        language=lang
    )

    candidates = [
        SmartReplyCandidate(
            tone=item['tone'],
            language=lang,
            reply_text=item['text'],
            is_clarification_request=(item['tone'] == 'CLARIFICATION_REQUEST')
        )
        for item in response_items
    ]

    return {'suggested_replies': candidates}

def moderation_gate_agent(state: CommunityGraphState) -> Dict[str, Any]:
    # Absolute invariant: can_auto_post is ALWAYS False. Human approval is strictly mandatory.
    result = CommunityAgentResult(
        comment_id=state.get('comment_id', 'unknown'),
        classification=state.get('classification') or CommentClassificationOutput(
            category='NEUTRAL', confidence=0.5, explanation='Default fallback', recommended_action='IGNORE'
        ),
        suggested_replies=state.get('suggested_replies', []),
        requires_human_approval=True,
        can_auto_post=False
    )
    return {'result': result}

def create_community_graph():
    workflow = StateGraph(CommunityGraphState)
    workflow.add_node("classify", comment_sanitization_and_classification_agent)
    workflow.add_node("generate_replies", reply_generation_agent)
    workflow.add_node("moderation_gate", moderation_gate_agent)

    workflow.set_entry_point("classify")
    workflow.add_edge("classify", "generate_replies")
    workflow.add_edge("generate_replies", "moderation_gate")
    workflow.add_edge("moderation_gate", END)

    return workflow.compile()

