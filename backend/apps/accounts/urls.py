from django.urls import path
from .views import OrganizationListCreateView, OrganizationDetailView

urlpatterns = [
    path('organizations/', OrganizationListCreateView.as_view(), name='organization_list_create'),
    path('organizations/<uuid:pk>/', OrganizationDetailView.as_view(), name='organization_detail'),
]

