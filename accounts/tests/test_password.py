from django.contrib.auth import get_user_model
from django.test import TestCase

from accounts.models import Role


class PasswordHashingTests(TestCase):
    def test_password_is_hashed_and_verifiable(self):
        role = Role.objects.create(name="admin")
        user_model = get_user_model()
        user = user_model.objects.create_user(email="hash@test.com", password="TestPassword123!", role=role)
        self.assertNotEqual(user.password, "TestPassword123!")
        self.assertTrue(user.check_password("TestPassword123!"))
