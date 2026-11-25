from django.urls import path
from .views import (
    HealthCheckView,
    LivenessHealthView,
    ReadinessHealthView,
    ServiceRegistryView,
    HardwareMetricsView,
    TaskExecutionListView,
    TaskCancelView,
    TaskRecoveryTriggerView,
    SystemIncidentListView,
    IncidentAcknowledgeView,
    IncidentResolveView,
    SystemOverviewView,
)

urlpatterns = [
    # Health checks
    path('health/', HealthCheckView.as_view(), name='health_check'),
    path('health/live/', LivenessHealthView.as_view(), name='health_liveness'),
    path('health/ready/', ReadinessHealthView.as_view(), name='health_readiness'),
    path('health/services/', ServiceRegistryView.as_view(), name='health_services'),

    # Metrics & Overview
    path('overview/', SystemOverviewView.as_view(), name='system_overview'),
    path('resources/', HardwareMetricsView.as_view(), name='hardware_resources'),

    # Task Monitoring & Recovery
    path('tasks/', TaskExecutionListView.as_view(), name='task_execution_list'),
    path('tasks/<str:task_id>/cancel/', TaskCancelView.as_view(), name='task_cancel'),
    path('tasks/recover/', TaskRecoveryTriggerView.as_view(), name='task_recover'),

    # Incidents
    path('incidents/', SystemIncidentListView.as_view(), name='system_incidents'),
    path('incidents/<uuid:pk>/acknowledge/', IncidentAcknowledgeView.as_view(), name='incident_acknowledge'),
    path('incidents/<uuid:pk>/resolve/', IncidentResolveView.as_view(), name='incident_resolve'),
]
