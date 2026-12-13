from functools import wraps
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from .models import UserProfile, role_of


def role_required(*allowed):
    def deco(view):
        @wraps(view)
        @login_required
        def wrapper(request, *a, **kw):
            if role_of(request.user) not in allowed:
                raise PermissionDenied("Your role does not allow this action.")
            return view(request, *a, **kw)
        return wrapper
    return deco


inspector_required = role_required(UserProfile.ADMIN, UserProfile.INSPECTOR)
admin_required = role_required(UserProfile.ADMIN)
