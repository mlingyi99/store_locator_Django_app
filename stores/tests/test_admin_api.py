from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from stores.models import Store
from stores.tests.helpers import create_store, create_user, seed_roles


class AdminStoreApiTests(TestCase):
    def setUp(self):
        cache.clear()
        admin_role, viewer_role = seed_roles()
        self.admin_user = create_user("admin@test.com", admin_role)
        self.viewer_user = create_user("viewer@test.com", viewer_role)
        self.store = create_store("S0003", 42.1, -71.1, store_type="regular")

    def test_create_store_requires_permission(self):
        client = APIClient()
        payload = {
            "store_id": "S1005",
            "name": "Test Store",
            "store_type": "regular",
            "status": "active",
            "latitude": 42.0,
            "longitude": -71.0,
            "address_street": "100 Main St",
            "address_city": "Boston",
            "address_state": "MA",
            "address_postal_code": "02114",
            "address_country": "USA",
            "phone": "617-555-0100",
            "services": ["pharmacy"],
            "hours_mon": "08:00-22:00",
            "hours_tue": "08:00-22:00",
            "hours_wed": "08:00-22:00",
            "hours_thu": "08:00-22:00",
            "hours_fri": "08:00-22:00",
            "hours_sat": "09:00-21:00",
            "hours_sun": "10:00-20:00",
        }

        client.force_authenticate(user=self.viewer_user)
        response = client.post("/api/admin/stores", payload, format="json")
        self.assertEqual(response.status_code, 403)

        client.force_authenticate(user=self.admin_user)
        response = client.post("/api/admin/stores", payload, format="json")
        self.assertEqual(response.status_code, 201)

    def test_patch_rejects_invalid_fields(self):
        client = APIClient()
        client.force_authenticate(user=self.admin_user)
        response = client.patch(
            f"/api/admin/stores/{self.store.store_id}",
            {"address_city": "New York"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_delete_sets_inactive(self):
        client = APIClient()
        client.force_authenticate(user=self.admin_user)
        response = client.delete(f"/api/admin/stores/{self.store.store_id}")
        self.assertEqual(response.status_code, 204)
        self.store.refresh_from_db()
        self.assertEqual(self.store.status, "inactive")
