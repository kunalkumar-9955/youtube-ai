from django.urls import path
from .views import HealthCheckView, SystemOverviewView

urlpatterns = [
    path('', HealthCheckView.as_view(), name='health_check'),
    path('overview/', SystemOverviewView.as_view(), name='system_overview'),
]

