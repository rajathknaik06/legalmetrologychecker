from .models import UserProfile, role_of


def roles(request):
    r = role_of(request.user)
    return {"user_role": r, "can_scan": r in (UserProfile.ADMIN, UserProfile.INSPECTOR), "is_admin_role": r == UserProfile.ADMIN}
