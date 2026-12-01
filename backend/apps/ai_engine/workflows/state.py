from typing import TypedDict, List, Dict, Any, Optional

class ResearchWorkflowState(TypedDict, total=False):
    """
    Shared mutable state flowing through the 5 LangGraph agents.
    Enforces workspace isolation, resource tracking, and error bubbling.
    """
    topic_title: str
    organization_id: str
    target_language: str
    target_format: Optional[str]
    parent_draft_id: Optional[str]
    raw_sources: List[Dict[str, Any]]
    knowledge_context: Optional[Dict[str, Any]]
    research_report: Optional[Dict[str, Any]]
    topic_angles: Optional[Dict[str, Any]]
    content_ideas: Optional[List[Dict[str, Any]]]
    selected_idea: Optional[Dict[str, Any]]
    script: Optional[Dict[str, Any]]
    review_result: Optional[Dict[str, Any]]
    agent_providers: Dict[str, str]
    fallback_reasons: Dict[str, str]
    status: str
    errors: List[str]
    tokens_consumed: int
    step_history: List[str]
    iteration_count: int
    max_iterations: int
