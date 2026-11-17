from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field

class SEOResearchOutput(BaseModel):
    target_keywords: List[str] = Field(description="High-opportunity search queries")
    primary_intent: str = Field(description="Viewer intent: HOW_TO, EXPLAINER, or PROBLEM_SOLVING")
    audience_pain_points: List[str] = Field(description="Viewer questions and common struggles")
    competitive_angles: List[str] = Field(description="Unique positioning differentiators")

class MetadataOptimizationOutput(BaseModel):
    title_candidates: List[Dict[str, Any]] = Field(description="Intent-aligned title options with character counts")
    description: str = Field(description="Structured YouTube description with timestamps and CTAs")
    tags: List[str] = Field(description="Targeted tags without keyword stuffing")
    hashtags: List[str] = Field(description="2-5 relevant hashtags")

class ChannelAnalyticsOutput(BaseModel):
    growth_trend: str = Field(description="UP, DOWN, or STABLE")
    retention_assessment: str = Field(description="Analysis of viewer retention and average duration")
    key_findings: List[str] = Field(description="Evidence-backed performance patterns")

class ContentStrategyOutput(BaseModel):
    recommended_topics: List[Dict[str, str]] = Field(description="Suggested topics backed by audience metrics")
    format_recommendations: List[str] = Field(description="Recommendations for Long-form vs Shorts")
    strategic_rationale: str = Field(description="Explanation of why these strategic pivots are recommended")

class PublishingReadinessOutput(BaseModel):
    is_ready_for_review: bool = Field(description="Whether draft is ready for human review")
    title_valid: bool = Field(description="Title length and formatting validity")
    description_valid: bool = Field(description="Description structure validity")
    video_hash_verified: bool = Field(description="SHA-256 binary hash presence and integrity")
    human_approval_status: str = Field(description="APPROVED, PENDING_APPROVAL, or DRAFT")
    can_public_publish: bool = Field(
        default=False,
        description="MANDATORY: Always False unless explicit affirmative human authorization is recorded"
    )
    checklist_items: List[Dict[str, Any]] = Field(description="Pre-flight checklist item pass/fail statuses")

