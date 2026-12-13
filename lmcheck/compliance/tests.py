import shutil, tempfile
from pathlib import Path
from django.conf import settings
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from .models import Scan

TMP = tempfile.mkdtemp()
SAMPLES = Path(settings.BASE_DIR) / "samples"
HAS_TESS = shutil.which("tesseract") is not None


def mkuser(name, role):
    u = User.objects.create_user(name, password="pw-12345-x")
    u.profile.role = role; u.profile.save()
    return u


@override_settings(MEDIA_ROOT=TMP)
class AppTests(TestCase):
    def setUp(self):
        self.insp, self.viewer = mkuser("insp", "INSPECTOR"), mkuser("view", "VIEWER")
        self.admin = User.objects.create_superuser("adm", "a@a.in", "pw-12345-x")

    def login(self, u):
        self.client.login(username=u.username, password="pw-12345-x")

    def listing_scan(self, **kw):
        self.login(self.insp)
        data = {"product_name": "CleanWave Dishwash Liquid", "brand": "CleanWave", "category": "Household", "panel_shape": "flat",
                "listing_text": "Net Quantity: 500 ml\nMRP Rs. 120.00 (Inclusive of all taxes)\nCustomer Care: 1800 123 4567 care@x.in", **kw}
        return self.client.post(reverse("scan_new"), data)

    def test_login_required_everywhere(self):
        for name in ("dashboard", "scan_list", "scan_new", "product_list"):
            r = self.client.get(reverse(name))
            self.assertEqual(r.status_code, 302); self.assertIn("/login/", r["Location"])
        self.assertEqual(self.client.get("/media/anything.jpg").status_code, 302)

    def test_viewer_cannot_scan(self):
        self.login(self.viewer)
        self.assertEqual(self.client.get(reverse("scan_new")).status_code, 403)
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)
        self.assertEqual(self.client.get(reverse("scan_list")).status_code, 200)

    def test_requires_image_or_text(self):
        self.login(self.insp)
        r = self.client.post(reverse("scan_new"), {"product_name": "X", "category": "Household", "panel_shape": "flat"})
        self.assertEqual(r.status_code, 200); self.assertEqual(Scan.objects.count(), 0)

    def test_rejects_non_image(self):
        self.login(self.insp)
        f = SimpleUploadedFile("a.png", b"not an image", content_type="image/png")
        r = self.client.post(reverse("scan_new"), {"product_name": "X", "category": "Household", "panel_shape": "flat", "image": f})
        self.assertEqual(Scan.objects.count(), 0)

    def test_listing_scan_report_and_history(self):
        r = self.listing_scan()
        scan = Scan.objects.get()
        self.assertRedirects(r, reverse("scan_detail", args=[scan.pk]))
        self.assertEqual(scan.status, "NON_COMPLIANT")                   # no manufacturer address, etc.
        self.assertTrue(scan.checks.filter(rule_id="LM-01", status="FAIL").exists())
        self.listing_scan()
        self.assertEqual(scan.product.scans.count(), 2)                  # same product -> history
        pdf = self.client.get(reverse("scan_pdf", args=[scan.pk]))
        self.assertEqual(pdf["Content-Type"], "application/pdf"); self.assertTrue(pdf.content.startswith(b"%PDF"))
        docx = self.client.get(reverse("scan_docx", args=[scan.pk]))
        self.assertTrue(docx.content.startswith(b"PK"))
        csv = self.client.get(reverse("scan_export_csv"))
        self.assertIn("LMC-", csv.content.decode()); self.assertIn("Non-compliant", csv.content.decode())

    def test_override_changes_verdict_and_survives_rerun(self):
        self.listing_scan()
        scan = Scan.objects.get()
        for c in scan.checks.filter(status="FAIL"):
            self.client.post(reverse("check_override", args=[scan.pk, c.pk]), {"override_status": "PASS", "override_note": "verified on pack"})
        scan.refresh_from_db()
        self.assertEqual(scan.fail_count, 0); self.assertNotEqual(scan.status, "NON_COMPLIANT")
        self.client.post(reverse("scan_rerun", args=[scan.pk]), {"ocr_text": scan.listing_text, "notes": "n"})
        scan.refresh_from_db()
        self.assertEqual(scan.fail_count, 0)
        self.assertTrue(scan.checks.filter(override_note="verified on pack").exists())

    def test_viewer_cannot_override_or_delete(self):
        self.listing_scan()
        scan = Scan.objects.get(); c = scan.checks.first()
        self.login(self.viewer)
        self.assertEqual(self.client.post(reverse("check_override", args=[scan.pk, c.pk]), {"override_status": "PASS"}).status_code, 403)
        self.assertEqual(self.client.post(reverse("scan_delete", args=[scan.pk])).status_code, 403)
        self.login(self.admin)
        self.client.post(reverse("scan_delete", args=[scan.pk]))
        self.assertEqual(Scan.objects.count(), 0)

    def test_search_filter(self):
        self.listing_scan()
        self.assertContains(self.client.get(reverse("scan_list"), {"q": "CleanWave"}), "CleanWave")
        self.assertNotContains(self.client.get(reverse("scan_list"), {"q": "zzzz"}), "LMC-")
        self.assertContains(self.client.get(reverse("dashboard")), "Enforcement dashboard")


    def test_image_scan_end_to_end(self):
        if not HAS_TESS:
            self.skipTest("tesseract missing")
        self.login(self.insp)
        img = SimpleUploadedFile("c.png", (SAMPLES / "sample_compliant.png").read_bytes(), content_type="image/png")
        ev = SimpleUploadedFile("e.png", (SAMPLES / "sample_noncompliant.png").read_bytes(), content_type="image/png")
        r = self.client.post(reverse("scan_new"), {"product_name": "CleanWave Dishwash Liquid", "category": "Household", "panel_shape": "flat",
                                                   "panel_width_mm": 100, "panel_height_mm": 140, "image": img, "evidence": [ev]})
        scan = Scan.objects.get()
        self.assertEqual(scan.status, "COMPLIANT"); self.assertTrue(scan.annotated); self.assertEqual(scan.evidence.count(), 1)
        self.assertEqual(self.client.get(scan.image.url).status_code, 200)          # logged-in users can open media
        self.assertTrue(self.client.get(reverse("scan_pdf", args=[scan.pk])).content.startswith(b"%PDF"))


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)
