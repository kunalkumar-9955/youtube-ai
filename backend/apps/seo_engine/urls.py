from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import SEOAnalysisViewSet, CompetitorResearchView, SEOEngineStatusView

router = DefaultRouter()
router.register(r'analyses', SEOAnalysisViewSet, basename='seo-analyses')

urlpatterns = [
    path('status/', SEOEngineStatusView.as_view(), name='seo-status'),
    path('competitors/analyze/', CompetitorResearchView.as_view(), name='competitor-analyze'),
    path('', include(router.urls)),
]

