from django.contrib.auth.models import User
from django.db import models

CATEGORIES = [("Household", "Household / general"), ("Food", "Food article"), ("Cosmetics", "Cosmetics / toiletries"),
              ("Electronics", "Electronics"), ("Garments", "Garments / textiles"), ("Medical", "Medical devices / drugs"), ("Other", "Other")]


class Product(models.Model):
    name = models.CharField(max_length=200)
    brand = models.CharField(max_length=120, blank=True)
    category = models.CharField(max_length=20, choices=CATEGORIES, default="Household")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("name", "brand")
        ordering = ["name"]

    def __str__(self):
        return f"{self.name}" + (f" ({self.brand})" if self.brand else "")

    @property
    def latest_scan(self):
        return self.scans.order_by("-created_at").first()


class Scan(models.Model):
    SOURCES = [("IMAGE", "Label image"), ("LISTING", "E-commerce listing text"), ("BOTH", "Label image + listing text")]
    STATUSES = [("COMPLIANT", "Compliant"), ("NON_COMPLIANT", "Non-compliant"), ("NEEDS_REVIEW", "Needs review")]
    SHAPES = [("flat", "Flat / rectangular panel"), ("cylindrical", "Cylindrical (bottle, can)"), ("other", "Other shape")]

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="scans")
    inspector = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name="scans")
    created_at = models.DateTimeField(auto_now_add=True)
    source_type = models.CharField(max_length=10, choices=SOURCES, default="IMAGE")
    image = models.ImageField(upload_to="scans/%Y/%m/", blank=True)
    annotated = models.ImageField(upload_to="annotated/", blank=True)
    listing_text = models.TextField(blank=True)
    listing_url = models.URLField(blank=True)
    location = models.CharField("Inspection location / store", max_length=200, blank=True)
    is_imported = models.BooleanField(default=False)
    perishable = models.BooleanField(default=False)
    panel_shape = models.CharField(max_length=12, choices=SHAPES, default="flat")
    panel_width_mm = models.FloatField(null=True, blank=True)
    panel_height_mm = models.FloatField(null=True, blank=True)
    photo_width_mm = models.FloatField(null=True, blank=True)
    ocr_text = models.TextField(blank=True)
    ocr_words = models.JSONField(default=list, blank=True)
    ocr_backend = models.CharField(max_length=20, blank=True)
    ocr_confidence = models.FloatField(default=0)
    extracted = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=15, choices=STATUSES, default="NEEDS_REVIEW", db_index=True)
    score = models.PositiveSmallIntegerField(default=0)
    fail_count = models.PositiveSmallIntegerField(default=0)
    warn_count = models.PositiveSmallIntegerField(default=0)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Scan #{self.pk} - {self.product}"

    @property
    def reference(self):
        return f"LMC-{self.created_at:%Y%m}-{self.pk:05d}"

    def meta(self):
        return {"category": self.product.category, "imported": self.is_imported, "perishable": self.perishable,
                "product_name": self.product.name, "panel_width_mm": self.panel_width_mm, "panel_height_mm": self.panel_height_mm,
                "panel_shape": self.panel_shape, "photo_width_mm": self.photo_width_mm}

    def recompute(self):
        from engine.rules import verdict
        checks = [{"status": c.effective_status, "severity": c.severity} for c in self.checks.all()]
        self.status, self.score, self.fail_count, self.warn_count = verdict(checks)
        self.save(update_fields=["status", "score", "fail_count", "warn_count"])


class CheckResult(models.Model):
    STATUSES = [("PASS", "Pass"), ("FAIL", "Fail"), ("WARN", "Warning"), ("REVIEW", "Manual review"), ("NA", "Not applicable")]
    OVERRIDES = [("", "No override"), ("PASS", "Inspector: compliant"), ("FAIL", "Inspector: violation confirmed"), ("NA", "Inspector: not applicable")]
    scan = models.ForeignKey(Scan, on_delete=models.CASCADE, related_name="checks")
    order = models.PositiveSmallIntegerField(default=0)
    rule_id = models.CharField(max_length=10)
    title = models.CharField(max_length=200)
    ref = models.CharField(max_length=80)
    severity = models.CharField(max_length=6, default="major")
    status = models.CharField(max_length=6, choices=STATUSES)
    message = models.TextField(blank=True)
    found = models.CharField(max_length=250, blank=True)
    override_status = models.CharField(max_length=6, choices=OVERRIDES, blank=True)
    override_note = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["scan", "order"]

    @property
    def effective_status(self):
        return self.override_status or self.status


class Evidence(models.Model):
    scan = models.ForeignKey(Scan, on_delete=models.CASCADE, related_name="evidence")
    image = models.ImageField(upload_to="evidence/%Y/%m/")
    caption = models.CharField(max_length=200, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Evidence for scan {self.scan_id}"
