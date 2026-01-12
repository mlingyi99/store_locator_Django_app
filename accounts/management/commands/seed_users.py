from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from accounts.models import Role


DEFAULT_PASSWORD = "TestPassword123!"
DEFAULT_USERS = [
    ("admin@test.com", "admin"),
    ("marketer@test.com", "marketer"),
    ("viewer@test.com", "viewer"),
]


class Command(BaseCommand):
    help = "Seed demo users for admin/marketer/viewer roles."

    def handle(self, *args, **options):
        user_model = get_user_model()
        for email, role_name in DEFAULT_USERS:
            role, _ = Role.objects.get_or_create(name=role_name)
            user, created = user_model.objects.get_or_create(email=email, defaults={"role": role, "is_active": True})
            if created:
                user.set_password(DEFAULT_PASSWORD)
                user.save(update_fields=["password"])
        self.stdout.write(self.style.SUCCESS("Demo users seeded."))
