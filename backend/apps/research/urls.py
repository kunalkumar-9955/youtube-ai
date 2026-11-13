from django.urls import path
from .views import (
    ResearchTopicListCreateView,
    ResearchTopicDetailView,
    ContentIdeaListView,
    ScriptVersionListView,
    TriggerResearchWorkflowView,
    AIProviderStatusView,
    AIPromptTestView
)

urlpatterns = [
    path('topics/', ResearchTopicListCreateView.as_view(), name='research_topic_list_create'),
    path('topics/<uuid:pk>/', ResearchTopicDetailView.as_view(), name='research_topic_detail'),
    path('ideas/', ContentIdeaListView.as_view(), name='content_idea_list'),
    path('scripts/', ScriptVersionListView.as_view(), name='script_version_list'),
    path('pipeline/trigger/', TriggerResearchWorkflowView.as_view(), name='trigger_research_pipeline'),
    path('status/ai/', AIProviderStatusView.as_view(), name='ai_provider_status'),
    path('test/prompt/', AIPromptTestView.as_view(), name='ai_prompt_test'),
]
