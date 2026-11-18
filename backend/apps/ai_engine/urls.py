from django.urls import path
from apps.ai_engine.views import (
    AgentPermissionListView, AgentPermissionUpdateView,
    EmergencyStopAgentView, AgentExecutionLogListView
)

urlpatterns = [
    path('permissions/', AgentPermissionListView.as_view(), name='agent_permissions_list'),
    path('permissions/<uuid:pk>/', AgentPermissionUpdateView.as_view(), name='agent_permission_update'),
    path('permissions/<uuid:pk>/emergency-stop/', EmergencyStopAgentView.as_view(), name='agent_emergency_stop'),
    path('logs/', AgentExecutionLogListView.as_view(), name='agent_execution_logs'),
]

