import logging
from django.contrib.auth import get_user_model
from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.exceptions import PermissionDenied, ValidationError, NotFound
from rest_framework_simplejwt.tokens import RefreshToken

from .models import Organization, Membership
from .serializers import (
    OrganizationSerializer,
    MembershipSerializer,
    MembershipUpdateSerializer,
    InviteMemberSerializer,
    UserRegistrationSerializer,
    UserProfileSerializer
)
from apps.core.permissions import IsTenantMember, IsTenantAdminOrOwner
from apps.core.models import AuditLog

logger = logging.getLogger('tubepilot.accounts')
User = get_user_model()


class RegisterView(generics.CreateAPIView):
    """
    Public registration endpoint provisioning a new User and their default tenant Organization.
    Applies strict password validation and authentication rate limits.
    """
    serializer_class = UserRegistrationSerializer
    permission_classes = [AllowAny]
    throttle_scope = 'auth'

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

        # Generate initial JWT tokens for immediate seamless login
        refresh = RefreshToken.for_user(user)
        user_data = UserProfileSerializer(user).data

        AuditLog.objects.create(
            action='CREATE',
            entity_type='User',
            entity_id=str(user.id),
            actor=user,
            details={'username': user.username, 'email': user.email}
        )

        return Response({
            'status': 'success',
            'user': user_data,
            'tokens': {
                'refresh': str(refresh),
                'access': str(refresh.access_token),
            }
        }, status=status.HTTP_201_CREATED)


class UserProfileView(generics.RetrieveAPIView):
    """
    Retrieves the authenticated user's profile and workspace memberships.
    """
    serializer_class = UserProfileSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user


class LogoutView(APIView):
    """
    Blacklists the provided JWT refresh token on logout, immediately revoking refresh capability.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        refresh_token = request.data.get('refresh')
        if not refresh_token:
            raise ValidationError({'refresh': 'Refresh token is required to perform logout.'})
        try:
            token = RefreshToken(refresh_token)
            token.blacklist()
            return Response({'status': 'success', 'detail': 'Token revoked successfully.'}, status=status.HTTP_200_OK)
        except Exception as e:
            logger.warning("Token blacklisting failed during logout: %s", e)
            return Response({'status': 'error', 'detail': 'Invalid or expired token.'}, status=status.HTTP_400_BAD_REQUEST)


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


class OrganizationMembersView(APIView):
    """
    List team members of an organization or invite/add a member.
    Adding members requires OWNER or ADMIN role.
    """
    permission_classes = [IsAuthenticated]

    def _get_org_and_verify_access(self, request, org_id):
        org = Organization.objects.filter(id=org_id).first()
        if not org:
            raise NotFound("Organization not found.")
        if request.user.is_superuser:
            return org, 'OWNER'
        membership = request.user.memberships.filter(organization=org).first()
        if not membership:
            raise PermissionDenied("You are not a member of this organization.")
        return org, membership.role

    def get(self, request, org_id):
        org, _ = self._get_org_and_verify_access(request, org_id)
        members = Membership.objects.filter(organization=org).select_related('user', 'organization')
        serializer = MembershipSerializer(members, many=True)
        return Response({'results': serializer.data})

    def post(self, request, org_id):
        org, role = self._get_org_and_verify_access(request, org_id)
        if role not in ['OWNER', 'ADMIN']:
            raise PermissionDenied("Only Owners and Admins can invite new members.")

        serializer = InviteMemberSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        target_identifier = serializer.validated_data['username_or_email']
        new_role = serializer.validated_data['role']
        can_approve = serializer.validated_data['can_approve_videos']

        target_user = User.objects.filter(username=target_identifier).first() or \
                      User.objects.filter(email=target_identifier).first()
        if not target_user:
            raise NotFound(f"User '{target_identifier}' not found.")

        if Membership.objects.filter(organization=org, user=target_user).exists():
            raise ValidationError(f"User '{target_user.username}' is already a member of {org.name}.")

        membership = Membership.objects.create(
            organization=org,
            user=target_user,
            role=new_role,
            can_approve_videos=can_approve
        )

        AuditLog.objects.create(
            action='CREATE',
            entity_type='Membership',
            entity_id=str(membership.id),
            actor=request.user,
            details={'target_user': target_user.username, 'role': new_role, 'org': org.name}
        )

        return Response(MembershipSerializer(membership).data, status=status.HTTP_201_CREATED)


class MembershipDetailView(APIView):
    """
    Update a member's role or remove a member from the organization.
    Requires OWNER or ADMIN role. Cannot remove or demote the last OWNER.
    """
    permission_classes = [IsAuthenticated]

    def _get_membership_and_verify_admin(self, request, membership_id):
        membership = Membership.objects.filter(id=membership_id).select_related('organization', 'user').first()
        if not membership:
            raise NotFound("Membership record not found.")

        if request.user.is_superuser:
            return membership

        caller_membership = request.user.memberships.filter(organization=membership.organization).first()
        if not caller_membership or caller_membership.role not in ['OWNER', 'ADMIN']:
            raise PermissionDenied("Only Owners and Admins can modify memberships.")
        return membership

    def patch(self, request, membership_id):
        membership = self._get_membership_and_verify_admin(request, membership_id)
        serializer = MembershipUpdateSerializer(membership, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        new_role = serializer.validated_data.get('role', membership.role)
        # Protect last owner
        if membership.role == 'OWNER' and new_role != 'OWNER':
            owner_count = Membership.objects.filter(organization=membership.organization, role='OWNER').count()
            if owner_count <= 1:
                raise ValidationError("Cannot demote the sole Owner of an organization.")

        updated_membership = serializer.save()
        AuditLog.objects.create(
            action='UPDATE',
            entity_type='Membership',
            entity_id=str(updated_membership.id),
            actor=request.user,
            details={'role': updated_membership.role, 'can_approve': updated_membership.can_approve_videos}
        )
        return Response(MembershipSerializer(updated_membership).data)

    def delete(self, request, membership_id):
        membership = self._get_membership_and_verify_admin(request, membership_id)

        # Protect last owner
        if membership.role == 'OWNER':
            owner_count = Membership.objects.filter(organization=membership.organization, role='OWNER').count()
            if owner_count <= 1:
                raise ValidationError("Cannot remove the sole Owner of an organization.")

        AuditLog.objects.create(
            action='DELETE',
            entity_type='Membership',
            entity_id=str(membership.id),
            actor=request.user,
            details={'revoked_user': membership.user.username, 'org': membership.organization.name}
        )
        membership.delete()
        return Response({'status': 'success', 'detail': 'Membership revoked successfully.'}, status=status.HTTP_204_NO_CONTENT)
