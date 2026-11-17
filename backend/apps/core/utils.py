import logging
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



def get_request_organization(request):
    """
    Safely resolves the active tenant Organization for the current request.
    """
    org = getattr(request, 'organization', None)
    if not org and hasattr(request, 'user') and request.user and request.user.is_authenticated:
        membership = request.user.memberships.select_related('organization').first()
        if membership:
            org = membership.organization
    return org
