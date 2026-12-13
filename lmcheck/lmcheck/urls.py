from django.conf import settings
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.urls import include, path, re_path
from django.views.static import serve

admin.site.site_header = "Legal Metrology Compliance Checker - Admin"

@login_required
def protected_media(request, path):
    """Uploaded labels / evidence are only served to logged-in users."""
    return serve(request, path, document_root=settings.MEDIA_ROOT)


urlpatterns = [
    path("admin/", admin.site.urls),
    path("login/", auth_views.LoginView.as_view(), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("dashboard/", include("dashboard.urls")),
    path("reports/", include("reports.urls")),
    path("", include("compliance.urls")),
    re_path(r"^media/(?P<path>.*)$", protected_media),
]
