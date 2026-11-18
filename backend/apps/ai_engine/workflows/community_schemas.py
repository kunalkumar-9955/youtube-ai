from typing import List, Optional
from pydantic import BaseModel, Field

class CommentClassificationOutput(BaseModel):
    category: str = Field(description="Category of the comment")
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    explanation: str = Field(description="Reasoning behind classification")
    recommended_action: str = Field(description="Recommended action: REPLY, IGNORE, FLAG_SPAM, INVESTIGATE")
    is_spam_or_abuse: bool = Field(default=False)
    spam_reasons: List[str] = Field(default_factory=list)


class SmartReplyCandidate(BaseModel):
    tone: str = Field(description="Tone of the reply: FRIENDLY, PROFESSIONAL, CLARIFICATION_REQUEST")
    language: str = Field(description="Language: ENGLISH, HINDI, HINGLISH")
    reply_text: str = Field(description="Suggested reply body")
    is_clarification_request: bool = Field(default=False)


class CommunityAgentResult(BaseModel):
    comment_id: str
    classification: CommentClassificationOutput
    suggested_replies: List[SmartReplyCandidate]
    requires_human_approval: bool = True
    can_auto_post: bool = False

