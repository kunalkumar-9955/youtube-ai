from django.urls import path
from apps.audience_intelligence.views import (
    AudienceDashboardView, RunAudienceAnalysisView,
    AudienceQuestionListView, ContentDemandSignalListView,
    ConvertSignalToTopicView
)

urlpatterns = [
    path('dashboard/', AudienceDashboardView.as_view(), name='audience_dashboard'),
    path('analyze/', RunAudienceAnalysisView.as_view(), name='audience_analyze'),
    path('questions/', AudienceQuestionListView.as_view(), name='audience_questions_list'),
    path('demand-signals/', ContentDemandSignalListView.as_view(), name='audience_demand_signals_list'),
    path('demand-signals/<uuid:signal_id>/convert-topic/', ConvertSignalToTopicView.as_view(), name='audience_convert_topic'),
]

