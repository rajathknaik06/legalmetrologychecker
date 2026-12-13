"""Create demo users and a few scans from the bundled sample labels."""
import shutil
from datetime import timedelta
from pathlib import Path
from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone
from accounts.models import UserProfile
from compliance.models import Scan
from compliance.services import get_or_create_product, run_scan

SAMPLES = Path(settings.BASE_DIR) / "samples"
SCANS = [  # (image, product, brand, category, imported, days ago, location)
    ("sample_compliant.png", "CleanWave Dishwash Liquid", "CleanWave", "Household", False, 26, "Bengaluru - Jayanagar store"),
    ("sample_noncompliant.png", "SparkleClean Floor Cleaner", "SparkleClean", "Household", False, 21, "Bengaluru - Shivajinagar market"),
    ("sample_imported.png", "Nordic Chef Knife Set", "Nordic Chef", "Household", True, 17, "Bengaluru - MG Road mall"),
    ("sample_noncompliant.png", "SparkleClean Floor Cleaner", "SparkleClean", "Household", False, 9, "Mysuru - Devaraja market"),
    ("sample_compliant.png", "CleanWave Dishwash Liquid", "CleanWave", "Household", False, 6, "Mysuru - supermarket"),
    ("sample_imported.png", "Nordic Chef Knife Set", "Nordic Chef", "Household", True, 2, "Online listing check"),
]


class Command(BaseCommand):
    help = "Seed demo users (admin / inspector / officer) and sample scans."

    def add_arguments(self, p):
        p.add_argument("--no-scans", action="store_true")

    def handle(self, *a, **o):
        for name, pw, role, su in [("admin", "Admin@12345", "ADMIN", True), ("inspector", "Inspector@123", "INSPECTOR", False), ("officer", "Officer@123", "VIEWER", False)]:
            u, created = User.objects.get_or_create(username=name, defaults={"is_staff": su, "is_superuser": su, "email": f"{name}@example.gov.in"})
            if created:
                u.set_password(pw); u.save()
            u.profile.role = role; u.profile.office = "Legal Metrology Dept. (demo)"; u.profile.save()
        self.stdout.write(self.style.SUCCESS("Users: admin / Admin@12345, inspector / Inspector@123, officer / Officer@123"))
        if o["no_scans"] or Scan.objects.exists():
            return
        insp = User.objects.get(username="inspector")
        for img, name, brand, cat, imp, days, loc in SCANS:
            dest = Path(settings.MEDIA_ROOT) / "scans" / "demo" / f"{len(list((Path(settings.MEDIA_ROOT) / 'scans' / 'demo').glob('*'))) if (Path(settings.MEDIA_ROOT) / 'scans' / 'demo').exists() else 0}_{img}"
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(SAMPLES / img, dest)
            scan = Scan.objects.create(product=get_or_create_product(name, brand, cat), inspector=insp, source_type="IMAGE", image=str(dest.relative_to(settings.MEDIA_ROOT)),
                                       location=loc, is_imported=imp, panel_width_mm=100, panel_height_mm=140)
            run_scan(scan)
            Scan.objects.filter(pk=scan.pk).update(created_at=timezone.now() - timedelta(days=days))
            self.stdout.write(f"  scan {scan.reference}: {scan.get_status_display()} ({scan.score}%)")
