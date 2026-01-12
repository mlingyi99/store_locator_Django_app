from django.test import TestCase
from rest_framework.test import APIClient

from stores.tests.helpers import create_store, seed_roles, create_user


class IntegrationTests(TestCase):
    def setUp(self):
        admin_role, _ = seed_roles()
        self.admin_user = create_user("admin@test.com", admin_role)
        create_store("S0008", 42.0, -71.0, store_type="regular")

    def test_login_and_access_protected_endpoint(self):
        client = APIClient()
        login = client.post(
            "/api/auth/login",
            {"email": "admin@test.com", "password": "TestPassword123!"},
            format="json",
        )
        self.assertEqual(login.status_code, 200)
        token = login.data["access_token"]

        response = client.get("/api/admin/stores", HTTP_AUTHORIZATION=f"Bearer {token}")
        self.assertEqual(response.status_code, 200)
