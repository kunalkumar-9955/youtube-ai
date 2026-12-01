from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, model_validator

class SourceItem(BaseModel):
    title: str
    channel_title: str
    view_count: int = 0
    url: str
    relevance_score: float = 0.5
    source_type: str = 'PUBLIC_METADATA'
    retrieval_date: Optional[str] = None
    supporting_claims: List[str] = Field(default_factory=list)
    is_verified_source: bool = False

class ClaimNote(BaseModel):
    claim: str
    classification: str = 'TRADITIONAL_BELIEF'  # SCRIPTURE_SUPPORTED, TRADITIONAL_BELIEF, ORAL_TRADITION, SYMBOLIC_INTERPRETATION, FACTUAL_VERIFIED, UNVERIFIED_CLAIM
    source_note: str = ''

class ResearchReport(BaseModel):
    """Output schema for Agent 1: Research Agent"""
    primary_topic: str
    category: str
    target_audience: str
    sources_analyzed: List[SourceItem] = Field(default_factory=list)
    core_insights: List[str] = Field(default_factory=list)
    claim_notes: List[ClaimNote] = Field(default_factory=list)
    unverified_warnings: List[str] = Field(default_factory=list)
    is_verified_research: bool = False
    provenance: str = 'PRIMARY_LLM'

class TopicAngleItem(BaseModel):
    angle_title: str
    hook_concept: str
    relevance_score: float
    why_it_works: str

class TopicAngles(BaseModel):
    """Output schema for Agent 2: Topic Discovery Agent"""
    angles: List[TopicAngleItem]

class ContentIdeaSchema(BaseModel):
    title: str
    format: str # 'SHORTS' or 'LONG_FORM'
    audience_profile: str
    content_angle: str
    hook: str
    estimated_duration_sec: int
    rationale: str

class ContentIdeaList(BaseModel):
    """Output schema for Agent 3: Strategy Agent"""
    ideas: List[ContentIdeaSchema]

class ContentPoint(BaseModel):
    point_number: int
    heading: str
    explanation: str
    claim_type: str = 'FACTUAL_VERIFIED'  # SCRIPTURE_SUPPORTED, TRADITIONAL_BELIEF, ORAL_TRADITION, SYMBOLIC_INTERPRETATION, FACTUAL_VERIFIED, UNVERIFIED_CLAIM

class SceneItem(BaseModel):
    scene_number: int
    visual_cue: str
    narration: str
    estimated_duration_sec: int = 8
    transition: str = 'CUT'
    visual_generation_prompt: str = ''
    sfx_suggestion: str = ''

class ScriptOutput(BaseModel):
    """Output schema for Agent 4: Script Generation Agent"""
    title: str
    language: str # 'en' or 'hi'
    format: str
    hook: str
    storyline: str
    content_points: List[ContentPoint] = Field(default_factory=list)
    scenes: List[SceneItem] = Field(default_factory=list)
    call_to_action: str
    full_script_text: str
    estimated_duration_sec: int = 45
    word_count: int = 0
    music_mood: str = ''
    pronunciation_notes: List[str] = Field(default_factory=list)
    recommended_duration_note: Optional[str] = None
    provenance: str = 'LIVE_OLLAMA'
    generation_metadata: Dict[str, Any] = Field(default_factory=dict)

class QualityReviewResult(BaseModel):
    """Output schema for Agent 5: Quality Review Agent"""
    passed: bool
    compliance_score: float
    score_100: int = 0
    score_breakdown: Dict[str, int] = Field(default_factory=dict)
    defect_flags: List[str] = Field(default_factory=list)
    rejection_reasons: List[str] = Field(default_factory=list)
    human_approval_required: bool = True
    notes: str
    revision_suggestions: Optional[str] = None
    review_provenance: str = 'DETERMINISTIC_AND_LLM'

    @model_validator(mode='after')
    def enforce_human_approval(self) -> 'QualityReviewResult':
        self.human_approval_required = True
        return self
