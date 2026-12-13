from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from compliance.models import Scan
from . import builders


@login_required
def scan_pdf(request, pk):
    scan = get_object_or_404(Scan.objects.select_related("product", "inspector"), pk=pk)
    r = HttpResponse(builders.build_pdf(scan), content_type="application/pdf")
    r["Content-Disposition"] = f'attachment; filename="{scan.reference}.pdf"'
    return r


@login_required
def scan_docx(request, pk):
    scan = get_object_or_404(Scan.objects.select_related("product", "inspector"), pk=pk)
    r = HttpResponse(builders.build_docx(scan), content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    r["Content-Disposition"] = f'attachment; filename="{scan.reference}.docx"'
    return r
