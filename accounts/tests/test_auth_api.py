from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import Permission, Role, RolePermission


class AuthFlowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.permission_users = Permission.objects.create(code="users.manage")
        cls.role_admin = Role.objects.create(name="admin")
        RolePermission.objects.create(role=cls.role_admin, permission=cls.permission_users)

        cls.role_viewer = Role.objects.create(name="viewer")

        user_model = get_user_model()
        cls.admin_user = user_model.objects.create_user(
            email="admin@test.com",
            password="TestPassword123!",
            role=cls.role_admin,
        )
        cls.viewer_user = user_model.objects.create_user(
            email="viewer@test.com",
            password="TestPassword123!",
            role=cls.role_viewer,
        )

    def test_login_refresh_logout_flow(self):
        client = APIClient()
        login = client.post(
            "/api/auth/login",
            {"email": "admin@test.com", "password": "TestPassword123!"},
            format="json",
        )
        self.assertEqual(login.status_code, 200)
        self.assertIn("access_token", login.data)
        self.assertIn("refresh_token", login.data)

        refresh = client.post(
            "/api/auth/refresh",
            {"refresh_token": login.data["refresh_token"]},
            format="json",
        )
        self.assertEqual(refresh.status_code, 200)
        self.assertIn("access_token", refresh.data)

        logout = client.post(
            "/api/auth/logout",
            {"refresh_token": login.data["refresh_token"]},
            format="json",
        )
        self.assertEqual(logout.status_code, 204)

        refresh_again = client.post(
            "/api/auth/refresh",
            {"refresh_token": login.data["refresh_token"]},
            format="json",
        )
        self.assertEqual(refresh_again.status_code, 401)

    def test_user_management_permissions(self):
        client = APIClient()
        client.force_authenticate(user=self.viewer_user)
        response = client.get("/api/admin/users")
        self.assertEqual(response.status_code, 403)

        client.force_authenticate(user=self.admin_user)
        response = client.get("/api/admin/users")
        self.assertEqual(response.status_code, 200)
