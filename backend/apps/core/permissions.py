from rest_framework import permissions

class IsTenantMember(permissions.BasePermission):
    """
    Ensures that the authenticated user is an active member of the organization
    owning the requested object.
    """
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True

        # Extract target organization
        organization = getattr(obj, 'organization', None)
        if organization is None and hasattr(obj, 'id') and obj.__class__.__name__ == 'Organization':
            organization = obj

        if not organization:
            return False

        return request.user.memberships.filter(organization=organization).exists()


class CanApproveContent(permissions.BasePermission):
    """
    Ensures that the user has explicit human sign-off authority within the organization.
    """
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True

        organization = getattr(obj, 'organization', None)
        if not organization:
            return False

        membership = request.user.memberships.filter(organization=organization).first()
        if not membership:
            return False

        return bool(membership.can_approve_videos or membership.role in ['OWNER', 'ADMIN', 'REVIEWER'])


class IsTenantAdminOrOwner(permissions.BasePermission):
    """
    Allows destructive or configuration actions only for Owners or Admins.
    """
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.is_superuser:
            return True

        organization = getattr(obj, 'organization', None)
        if organization is None and hasattr(obj, 'id') and obj.__class__.__name__ == 'Organization':
            organization = obj

        if not organization:
            return False

        membership = request.user.memberships.filter(organization=organization).first()
        if not membership:
            return False

        return membership.role in ['OWNER', 'ADMIN']

