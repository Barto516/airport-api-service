from django.contrib.auth import get_user_model
from django.test import TestCase


class UserModelTests(TestCase):
    def test_create_user_with_email(self) -> None:
        user = get_user_model().objects.create_user(
            "pilot@AIRPORT.com", "test-pass-123"
        )

        self.assertEqual(user.email, "pilot@airport.com")
        self.assertTrue(user.check_password("test-pass-123"))
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

    def test_email_is_required(self) -> None:
        with self.assertRaises(ValueError):
            get_user_model().objects.create_user("", "test-pass-123")

    def test_create_superuser(self) -> None:
        admin = get_user_model().objects.create_superuser(
            "admin@airport.com", "test-pass-123"
        )

        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_superuser)

    def test_superuser_must_have_admin_flags(self) -> None:
        for flag in ("is_staff", "is_superuser"):
            with self.subTest(flag), self.assertRaises(ValueError):
                get_user_model().objects.create_superuser(
                    "admin@airport.com", "test-pass-123", **{flag: False}
                )
