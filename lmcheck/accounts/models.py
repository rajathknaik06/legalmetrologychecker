from django.contrib.auth.models import User
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver


class UserProfile(models.Model):
    ADMIN, INSPECTOR, VIEWER = "ADMIN", "INSPECTOR", "VIEWER"
    ROLES = [(ADMIN, "Administrator"), (INSPECTOR, "Inspector (can scan)"), (VIEWER, "Officer (read-only)")]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    role = models.CharField(max_length=10, choices=ROLES, default=VIEWER)
    office = models.CharField("Office / jurisdiction", max_length=120, blank=True)

    def __str__(self):
        return f"{self.user.username} ({self.get_role_display()})"


@receiver(post_save, sender=User)
def create_profile(sender, instance, created, **kw):
    if created:
        UserProfile.objects.create(user=instance, role=UserProfile.ADMIN if instance.is_superuser else UserProfile.VIEWER)


def role_of(user):
    if not user.is_authenticated:
        return None
    if user.is_superuser:
        return UserProfile.ADMIN
    p = getattr(user, "profile", None)
    return p.role if p else UserProfile.VIEWER
