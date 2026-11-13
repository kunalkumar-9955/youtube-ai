from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import PermissionDenied
from .models import Organization, Membership
from .serializers import OrganizationSerializer, MembershipSerializer
from apps.core.permissions import IsTenantMember, IsTenantAdminOrOwner
from apps.core.models import AuditLog

class OrganizationListCreateView(generics.ListCreateAPIView):
    """
    List organizations that the authenticated user belongs to,
    or provision a new tenant organization (caller automatically becomes OWNER).
    """
    serializer_class = OrganizationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        if self.request.user.is_superuser:
            return Organization.objects.filter(is_active=True)
        org_ids = self.request.user.memberships.values_list('organization_id', flat=True)
        return Organization.objects.filter(id__in=org_ids, is_active=True)

    def perform_create(self, serializer):
        org = serializer.save()
        # Automatically make creator the Organization OWNER with full approval authority
        Membership.objects.create(
            user=self.request.user,
            organization=org,
            role='OWNER',
            can_approve_videos=True
        )
        AuditLog.objects.create(
            action='CREATE',
            entity_type='Organization',
            entity_id=str(org.id),
            actor=self.request.user,
            details={'name': org.name, 'slug': org.slug}
        )


class OrganizationDetailView(generics.RetrieveUpdateAPIView):
    """
    Retrieve or update an organization. Updates require OWNER or ADMIN role.
    """
    serializer_class = OrganizationSerializer
    permission_classes = [IsAuthenticated, IsTenantMember, IsTenantAdminOrOwner]

    def get_queryset(self):
        if self.request.user.is_superuser:
            return Organization.objects.all()
        org_ids = self.request.user.memberships.values_list('organization_id', flat=True)
        return Organization.objects.filter(id__in=org_ids)
