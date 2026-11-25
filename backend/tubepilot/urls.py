"""TubePilot URL Configuration."""
from django.contrib import admin
from django.urls import path, include
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from apps.core.views import (
    HealthCheckView,
    LivenessHealthView,
    ReadinessHealthView,
    ServiceRegistryView,
    HardwareMetricsView,
    SystemOverviewView
)
from apps.accounts.views import RegisterView, LogoutView

urlpatterns = [
    path('admin/', admin.site.urls),
    
    # Root & K8s Health Check Endpoints
    path('api/health/', HealthCheckView.as_view(), name='root_health_check'),
    path('api/health/live/', LivenessHealthView.as_view(), name='root_health_live'),
    path('api/health/ready/', ReadinessHealthView.as_view(), name='root_health_ready'),
    path('api/health/services/', ServiceRegistryView.as_view(), name='root_health_services'),

    # API v1 Health & Metrics
    path('api/v1/health/', HealthCheckView.as_view(), name='health_check'),
    path('api/v1/health/live/', LivenessHealthView.as_view(), name='health_live'),
    path('api/v1/health/ready/', ReadinessHealthView.as_view(), name='health_ready'),
    path('api/v1/health/services/', ServiceRegistryView.as_view(), name='health_services'),
    path('api/v1/health/resources/', HardwareMetricsView.as_view(), name='health_resources'),
    path('api/v1/overview/', SystemOverviewView.as_view(), name='system_overview'),
    path('api/v1/core/', include('apps.core.urls')),
    
    # Auth & Tokens
    path('api/v1/auth/register/', RegisterView.as_view(), name='auth_register'),
    path('api/v1/auth/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/v1/auth/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('api/v1/auth/logout/', LogoutView.as_view(), name='auth_logout'),
    
    # Domain Resources
    path('api/v1/accounts/', include('apps.accounts.urls')),
    path('api/v1/channels/', include('apps.channels.urls')),
    path('api/v1/research/', include('apps.research.urls')),
    path('api/v1/media/', include('apps.media_engine.urls')),
    path('api/v1/seo/', include('apps.seo_engine.urls')),
    path('api/v1/channel-manager/', include('apps.channel_manager.urls')),
    path('api/v1/analytics/', include('apps.analytics_engine.urls')),
    path('api/v1/publishing/', include('apps.publishing.urls')),
    path('api/v1/community/', include('apps.community_manager.urls')),
    path('api/v1/audience/', include('apps.audience_intelligence.urls')),
    path('api/v1/automations/', include('apps.automation_engine.urls')),
    path('api/v1/notifications/', include('apps.notifications.urls')),
    path('api/v1/agents/', include('apps.ai_engine.urls')),
    path('api/v1/intelligence/', include('apps.channel_intelligence.urls')),
]

from django.conf import settings
from django.conf.urls.static import static
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

