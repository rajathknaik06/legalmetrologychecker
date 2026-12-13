from django.contrib import admin
from .models import CheckResult, Evidence, Product, Scan


class CheckInline(admin.TabularInline):
    model = CheckResult
    extra = 0
    fields = ("rule_id", "title", "status", "override_status", "override_note")
    readonly_fields = ("rule_id", "title", "status")


class EvidenceInline(admin.TabularInline):
    model = Evidence
    extra = 0


@admin.register(Scan)
class ScanAdmin(admin.ModelAdmin):
    list_display = ("id", "product", "status", "score", "fail_count", "inspector", "created_at")
    list_filter = ("status", "product__category", "is_imported")
    search_fields = ("product__name", "product__brand", "location")
    inlines = [CheckInline, EvidenceInline]
    readonly_fields = ("ocr_words", "extracted")


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "brand", "category", "created_at")
    list_filter = ("category",)
    search_fields = ("name", "brand")
