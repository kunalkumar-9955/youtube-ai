from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field


class ChannelDiagnosticSummary(BaseModel):
    channel_id: str
    total_views: int = 0
    total_subscribers: int = 0
    average_view_duration_seconds: float = 0.0
    data_origin: str = Field(default="SYNTHETIC_HEURISTIC_SIMULATION")
    health_score: float = Field(default=80.0, ge=0.0, le=100.0)
    top_strengths: List[str] = Field(default_factory=list)
    top_weaknesses: List[str] = Field(default_factory=list)


class PerformanceEvaluationSummary(BaseModel):
    video_id: str
    title: str
    average_retention_rate: float = Field(default=0.0, ge=0.0, le=100.0)
    ctr: float = Field(default=0.0, ge=0.0, le=100.0)
    drop_off_point_seconds: float = 0.0
    diagnostic_insight: str = ""


class DiscoveredTopicSummary(BaseModel):
    title: str
    target_cluster: str
    opportunity_score: float = Field(default=0.0, ge=0.0, le=100.0)
    audience_demand_evidence: Dict[str, Any] = Field(default_factory=dict)
    format_type: str = "LONG_FORM"


class StrategyProposalSummary(BaseModel):
    recommendation_type: str
    title: str
    rationale: str
    expected_impact: str
    series_plan: List[str] = Field(default_factory=list)


class IntelligenceGraphResult(BaseModel):
    channel_id: str
    organization_id: str
    data_origin: str
    channel_diagnostics: ChannelDiagnosticSummary
    performance_evaluations: List[PerformanceEvaluationSummary] = Field(default_factory=list)
    topic_opportunities: List[DiscoveredTopicSummary] = Field(default_factory=list)
    strategy_recommendations: List[StrategyProposalSummary] = Field(default_factory=list)
    requires_human_approval: bool = True
    can_auto_publish: bool = False
    iteration_count: int = 1
