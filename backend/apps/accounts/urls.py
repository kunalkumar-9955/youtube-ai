from django.urls import path
from .views import (
    RegisterView,
    UserProfileView,
    LogoutView,
    OrganizationListCreateView,
    OrganizationDetailView,
    OrganizationMembersView,
    MembershipDetailView
)

urlpatterns = [
    # Auth & Profile
    path('register/', RegisterView.as_view(), name='auth_register'),
    path('me/', UserProfileView.as_view(), name='auth_profile'),
    path('logout/', LogoutView.as_view(), name='auth_logout'),

    # Organizations
    path('organizations/', OrganizationListCreateView.as_view(), name='organization_list_create'),
    path('organizations/<uuid:pk>/', OrganizationDetailView.as_view(), name='organization_detail'),
    path('organizations/<uuid:org_id>/members/', OrganizationMembersView.as_view(), name='organization_members'),

    # Memberships
    path('memberships/<uuid:membership_id>/', MembershipDetailView.as_view(), name='membership_detail'),
]
