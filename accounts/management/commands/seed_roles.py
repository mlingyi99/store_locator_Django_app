from django.core.management.base import BaseCommand

from accounts.models import Permission, Role, RolePermission


ROLE_PERMISSIONS = {
    "admin": ["stores.view", "stores.manage", "stores.import", "users.manage"],
    "marketer": ["stores.view", "stores.manage", "stores.import"],
    "viewer": ["stores.view"],
}

PERMISSION_DESCRIPTIONS = {
    "stores.view": "View stores",
    "stores.manage": "Create/update/deactivate stores",
    "stores.import": "Import stores",
    "users.manage": "Manage users",
}


class Command(BaseCommand):
    help = "Seed default roles and permissions."

    def handle(self, *args, **options):
        permissions = {}
        for code, description in PERMISSION_DESCRIPTIONS.items():
            permissions[code], _ = Permission.objects.get_or_create(
                code=code, defaults={"description": description}
            )

        for role_name, permission_codes in ROLE_PERMISSIONS.items():
            role, _ = Role.objects.get_or_create(name=role_name)
            RolePermission.objects.filter(role=role).delete()
            for code in permission_codes:
                RolePermission.objects.get_or_create(role=role, permission=permissions[code])

        self.stdout.write(self.style.SUCCESS("Roles and permissions seeded."))
