from django.urls import path
from .views import (
    AnalyticsStatusView,
    AnalyticsDashboardView,
    AIAnalyticsInsightsView
)

urlpatterns = [
    path('status/', AnalyticsStatusView.as_view(), name='analytics-status'),
    path('dashboard/', AnalyticsDashboardView.as_view(), name='analytics-dashboard'),
    path('insights/', AIAnalyticsInsightsView.as_view(), name='analytics-ai-insights'),
]

