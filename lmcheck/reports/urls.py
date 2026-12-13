from django.urls import path
from . import views

urlpatterns = [
    path("scan/<int:pk>.pdf", views.scan_pdf, name="scan_pdf"),
    path("scan/<int:pk>.docx", views.scan_docx, name="scan_docx"),
]
