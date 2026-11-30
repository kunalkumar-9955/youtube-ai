from typing import List, Optional
from pydantic import BaseModel, Field, model_validator

class SourceItem(BaseModel):
    title: str
    channel_title: str
    view_count: int = 0
    url: str
    relevance_score: float = 0.5

class ResearchReport(BaseModel):
    """Output schema for Agent 1: Research Agent"""
    primary_topic: str
    category: str
    target_audience: str
    sources_analyzed: List[SourceItem] = Field(default_factory=list)
    core_insights: List[str] = Field(default_factory=list)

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

class SceneItem(BaseModel):
    scene_number: int
    visual_cue: str
    narration: str
    estimated_duration_sec: int

class ScriptOutput(BaseModel):
    """Output schema for Agent 4: Script Generation Agent"""
    title: str
    language: str # 'en' or 'hi'
    format: str
    hook: str
    storyline: str
    scenes: List[SceneItem] = Field(default_factory=list)
    call_to_action: str
    full_script_text: str

class QualityReviewResult(BaseModel):
    """Output schema for Agent 5: Quality Review Agent"""
    passed: bool
    compliance_score: float
    human_approval_required: bool = True
    notes: str
    revision_suggestions: Optional[str] = None

    @model_validator(mode='after')
    def enforce_human_approval(self) -> 'QualityReviewResult':
        self.human_approval_required = True
        return self

