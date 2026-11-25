from typing import TypedDict, List, Dict, Any, Optional

class ResearchWorkflowState(TypedDict):
    """
    Shared mutable state flowing through the 5 LangGraph agents.
    Enforces workspace isolation, resource tracking, and error bubbling.
    """
    topic_title: str
    organization_id: str
    target_language: str
    raw_sources: List[Dict[str, Any]]
    research_report: Optional[Dict[str, Any]]
    topic_angles: Optional[Dict[str, Any]]
    content_ideas: Optional[List[Dict[str, Any]]]
    selected_idea: Optional[Dict[str, Any]]
    script: Optional[Dict[str, Any]]
    review_result: Optional[Dict[str, Any]]
    status: str
    errors: List[str]
    tokens_consumed: int
    step_history: List[str]
    iteration_count: int
    max_iterations: int

