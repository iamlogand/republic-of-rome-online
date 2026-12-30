from functools import wraps

from django.conf import settings
from django.http import JsonResponse


def require_test_endpoints(view_func):
    """Return 403 when TEST_ENDPOINTS_ENABLED is not set."""

    @wraps(view_func)
    def wrapper(*args, **kwargs):
        if not settings.TEST_ENDPOINTS_ENABLED:
            return JsonResponse({}, status=403)
        return view_func(*args, **kwargs)

    return wrapper
