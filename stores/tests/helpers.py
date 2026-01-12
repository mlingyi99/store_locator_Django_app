from decimal import Decimal

from django.contrib.auth import get_user_model

from accounts.models import Permission, Role, RolePermission
from stores.models import Service, Store

DEFAULT_ADDRESS = {
    "address_street": "100 Main St",
    "address_city": "Boston",
    "address_state": "MA",
    "address_postal_code": "02114",
    "address_country": "USA",
    "phone": "617-555-0100",
}


def seed_roles():
    perms = {}
    for code in ["stores.view", "stores.manage", "stores.import", "users.manage"]:
        perms[code], _ = Permission.objects.get_or_create(code=code)

    admin_role, _ = Role.objects.get_or_create(name="admin")
    viewer_role, _ = Role.objects.get_or_create(name="viewer")

    RolePermission.objects.get_or_create(role=admin_role, permission=perms["stores.view"])
    RolePermission.objects.get_or_create(role=admin_role, permission=perms["stores.manage"])
    RolePermission.objects.get_or_create(role=admin_role, permission=perms["stores.import"])
    RolePermission.objects.get_or_create(role=admin_role, permission=perms["users.manage"])

    RolePermission.objects.get_or_create(role=viewer_role, permission=perms["stores.view"])

    return admin_role, viewer_role


def create_user(email: str, role: Role):
    user_model = get_user_model()
    return user_model.objects.create_user(email=email, password="TestPassword123!", role=role)


def create_store(
    store_id: str,
    lat: float,
    lon: float,
    store_type: str = "regular",
    status: str = "active",
    services: list[str] | None = None,
    hours: str = "08:00-22:00",
):
    store = Store.objects.create(
        store_id=store_id,
        name=f"Store {store_id}",
        store_type=store_type,
        status=status,
        latitude=Decimal(str(lat)),
        longitude=Decimal(str(lon)),
        hours_mon=hours,
        hours_tue=hours,
        hours_wed=hours,
        hours_thu=hours,
        hours_fri=hours,
        hours_sat=hours,
        hours_sun=hours,
        **DEFAULT_ADDRESS,
    )
    if services:
        service_objs = []
        for code in services:
            service, _ = Service.objects.get_or_create(code=code)
            service_objs.append(service)
        store.services.set(service_objs)
    return store
