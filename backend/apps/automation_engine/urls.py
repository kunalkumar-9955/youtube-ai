from django.urls import path
from apps.automation_engine.views import (
    AutomationWorkflowListCreateView, AutomationWorkflowDetailView,
    RunWorkflowManualView, ToggleWorkflowStateView,
    AutomationExecutionListView
)

urlpatterns = [
    path('workflows/', AutomationWorkflowListCreateView.as_view(), name='automation_workflow_list_create'),
    path('workflows/<uuid:pk>/', AutomationWorkflowDetailView.as_view(), name='automation_workflow_detail'),
    path('workflows/<uuid:workflow_id>/run/', RunWorkflowManualView.as_view(), name='automation_workflow_run'),
    path('workflows/<uuid:workflow_id>/toggle/', ToggleWorkflowStateView.as_view(), name='automation_workflow_toggle'),
    path('executions/', AutomationExecutionListView.as_view(), name='automation_execution_list'),
]

