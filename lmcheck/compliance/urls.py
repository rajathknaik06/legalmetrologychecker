from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("scans/", views.scan_list, name="scan_list"),
    path("scans/new/", views.scan_new, name="scan_new"),
    path("scans/export.csv", views.scan_export_csv, name="scan_export_csv"),
    path("scans/<int:pk>/", views.scan_detail, name="scan_detail"),
    path("scans/<int:pk>/rerun/", views.scan_rerun, name="scan_rerun"),
    path("scans/<int:pk>/evidence/", views.add_evidence, name="add_evidence"),
    path("scans/<int:pk>/delete/", views.scan_delete, name="scan_delete"),
    path("scans/<int:pk>/checks/<int:check_id>/override/", views.check_override, name="check_override"),
    path("products/", views.product_list, name="product_list"),
    path("products/<int:pk>/", views.product_detail, name="product_detail"),
]
