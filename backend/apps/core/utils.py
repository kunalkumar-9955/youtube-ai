import logging
from django.conf import settings
from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status

logger = logging.getLogger('tubepilot.exceptions')

def custom_exception_handler(exc, context):
    """
    Standardize all DRF error responses into a consistent JSON shape:
    {
        "status": "error",
        "error_type": "...",
        "detail": "...",
        "errors": { ... }
    }
    """
    response = exception_handler(exc, context)

    if response is not None:
        data = response.data
        detail = "An error occurred."
        errors = {}

        if isinstance(data, dict):
            if 'detail' in data:
                detail = str(data['detail'])
            errors = data
        elif isinstance(data, list):
            errors = {'non_field_errors': data}
            detail = str(data[0]) if data else detail

        custom_data = {
            'status': 'error',
            'status_code': response.status_code,
            'error_type': exc.__class__.__name__,
            'detail': detail,
            'errors': errors,
        }
        response.data = custom_data
    else:
        # Unhandled server exception
        logger.exception("Unhandled server exception: %s", exc, exc_info=exc)
        custom_data = {
            'status': 'error',
            'status_code': status.HTTP_500_INTERNAL_SERVER_ERROR,
            'error_type': exc.__class__.__name__,
            'detail': 'Internal server error. Please check backend logs.',
            'errors': {},
        }
        response = Response(custom_data, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    return response



from rest_framework.exceptions import PermissionDenied
from apps.accounts.models import Organization

def get_request_organization(request, required: bool = False):
    """
    Safely resolves and validates the active tenant Organization for the current request.
    Checks 'X-Organization-ID' header, query parameter, or payload data.
    Validates server-side that the authenticated user belongs to the requested organization.
    Never allows cross-tenant access via arbitrary organization ID injection.
    """
    user = getattr(request, 'user', None)

    # 1. Check explicit tenant ID from headers, query params, or parsed body
    target_org_id = None
    if hasattr(request, 'headers'):
        target_org_id = request.headers.get('X-Organization-ID') or request.headers.get('X-Workspace-ID')
    if not target_org_id and hasattr(request, 'query_params'):
        target_org_id = request.query_params.get('organization_id') or request.query_params.get('organization')
    if not target_org_id and hasattr(request, 'data') and isinstance(request.data, dict):
        target_org_id = request.data.get('organization_id') or request.data.get('organization')

    if target_org_id:
        if user and user.is_authenticated:
            if user.is_superuser:
                org = Organization.objects.filter(id=target_org_id).first()
                if not org and required:
                    raise PermissionDenied(f"Organization '{target_org_id}' not found.")
                return org

            membership = user.memberships.filter(organization_id=target_org_id).select_related('organization').first()
            if not membership:
                raise PermissionDenied(f"Unauthorized: You are not a member of organization '{target_org_id}'.")
            return membership.organization
        elif getattr(settings, 'DEBUG', False):
            return Organization.objects.filter(id=target_org_id).first()
        else:
            raise PermissionDenied("Authentication required to access organization resources.")

    # 2. Derive tenant from user's active memberships
    if user and user.is_authenticated:
        membership = user.memberships.select_related('organization').first()
        if membership:
            return membership.organization
        if user.is_superuser:
            return Organization.objects.first()
        if required:
            raise PermissionDenied("User does not belong to any active organization.")
        return None

    # 3. Development fallback
    if getattr(settings, 'DEBUG', False):
        org = Organization.objects.first()
        if not org and required:
            org = Organization.objects.create(name="Default Studio")
        return org

    if required:
        raise PermissionDenied("Authentication required to access tenant organization.")
    return None
