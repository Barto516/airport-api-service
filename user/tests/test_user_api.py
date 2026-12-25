from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

REGISTER_URL = reverse("user:register")
PROFILE_URL = reverse("user:profile")
TOKEN_URL = reverse("user:token")
REFRESH_URL = reverse("user:token-refresh")
VERIFY_URL = reverse("user:token-verify")
LOGOUT_URL = reverse("user:logout")

EMAIL = "pilot@airport.com"
PASSWORD = "Sky-high-2026"
NEW_PASSWORD = "Runway-27-left"


class RegistrationTests(APITestCase):
    def test_register_user(self) -> None:
        response = self.client.post(
            REGISTER_URL,
            {"email": EMAIL, "password": PASSWORD, "first_name": "Amelia"},
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertNotIn("password", response.data)
        user = get_user_model().objects.get(email=EMAIL)
        self.assertEqual(user.first_name, "Amelia")
        self.assertTrue(user.check_password(PASSWORD))

    def test_register_cannot_create_staff_user(self) -> None:
        self.client.post(
            REGISTER_URL,
            {
                "email": EMAIL,
                "password": PASSWORD,
                "is_staff": True,
                "is_superuser": True,
            },
        )

        user = get_user_model().objects.get(email=EMAIL)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

    def test_email_is_unique_regardless_of_letter_case(self) -> None:
        get_user_model().objects.create_user(EMAIL, PASSWORD)

        for email in (EMAIL, "pilot@AIRPORT.com", "Pilot@airport.com"):
            with self.subTest(email):
                response = self.client.post(
                    REGISTER_URL, {"email": email, "password": PASSWORD}
                )
                self.assertEqual(
                    response.status_code, status.HTTP_400_BAD_REQUEST
                )
                self.assertIn("email", response.data)

    def test_weak_passwords_are_rejected(self) -> None:
        for password in ("Ab1!", "password123", "9843217650", EMAIL):
            with self.subTest(password):
                response = self.client.post(
                    REGISTER_URL, {"email": EMAIL, "password": password}
                )
                self.assertEqual(
                    response.status_code, status.HTTP_400_BAD_REQUEST
                )
                self.assertIn("password", response.data)

        self.assertFalse(get_user_model().objects.exists())


class TokenTests(APITestCase):
    def setUp(self) -> None:
        self.user = get_user_model().objects.create_user(EMAIL, PASSWORD)

    def get_tokens(self) -> dict:
        response = self.client.post(
            TOKEN_URL, {"email": EMAIL, "password": PASSWORD}
        )
        return response.data

    def get_profile_status(self, access: str) -> int:
        response = self.client.get(
            PROFILE_URL, headers={"authorization": f"Bearer {access}"}
        )
        return response.status_code

    def test_token_gives_access_to_profile(self) -> None:
        tokens = self.get_tokens()

        self.assertEqual(
            self.get_profile_status(tokens["access"]), status.HTTP_200_OK
        )
        self.assertEqual(
            self.get_profile_status("wrong"), status.HTTP_401_UNAUTHORIZED
        )
        verified = self.client.post(VERIFY_URL, {"token": tokens["access"]})
        self.assertEqual(verified.status_code, status.HTTP_200_OK)

    def test_login_ignores_letter_case_of_email(self) -> None:
        response = self.client.post(
            TOKEN_URL, {"email": "PILOT@Airport.com", "password": PASSWORD}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_login_fails_with_wrong_data_or_inactive_user(self) -> None:
        wrong_password = self.client.post(
            TOKEN_URL, {"email": EMAIL, "password": NEW_PASSWORD}
        )
        self.user.is_active = False
        self.user.save()
        inactive = self.client.post(
            TOKEN_URL, {"email": EMAIL, "password": PASSWORD}
        )

        for response in (wrong_password, inactive):
            self.assertEqual(
                response.status_code, status.HTTP_401_UNAUTHORIZED
            )
            self.assertNotIn("access", response.data)

    def test_refresh_token_can_be_used_once(self) -> None:
        refresh = self.get_tokens()["refresh"]

        first = self.client.post(REFRESH_URL, {"refresh": refresh})
        second = self.client.post(REFRESH_URL, {"refresh": refresh})

        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertEqual(
            self.get_profile_status(first.data["access"]), status.HTTP_200_OK
        )
        self.assertEqual(second.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_logout_cancels_refresh_token(self) -> None:
        refresh = self.get_tokens()["refresh"]

        logout = self.client.post(LOGOUT_URL, {"refresh": refresh})
        refreshed = self.client.post(REFRESH_URL, {"refresh": refresh})

        self.assertEqual(logout.status_code, status.HTTP_200_OK)
        self.assertEqual(refreshed.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_password_change_cancels_old_tokens(self) -> None:
        tokens = self.get_tokens()

        self.client.patch(
            PROFILE_URL,
            {"password": NEW_PASSWORD},
            headers={"authorization": f"Bearer {tokens['access']}"},
        )
        refreshed = self.client.post(
            REFRESH_URL, {"refresh": tokens["refresh"]}
        )

        self.assertEqual(
            self.get_profile_status(tokens["access"]),
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.get_profile_status(refreshed.data["access"]),
            status.HTTP_401_UNAUTHORIZED,
        )


class ProfileTests(APITestCase):
    def setUp(self) -> None:
        self.user = get_user_model().objects.create_user(EMAIL, PASSWORD)
        self.client.force_authenticate(self.user)

    def test_profile_requires_login(self) -> None:
        self.client.force_authenticate(None)

        response = self.client.get(PROFILE_URL)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_profile_shows_user_without_password(self) -> None:
        response = self.client.get(PROFILE_URL)

        self.assertEqual(
            response.data,
            {
                "id": self.user.id,
                "email": EMAIL,
                "first_name": "",
                "last_name": "",
                "is_staff": False,
            },
        )

    def test_update_profile(self) -> None:
        response = self.client.patch(
            PROFILE_URL,
            {
                "email": "Captain@Airport.com",
                "password": NEW_PASSWORD,
                "is_staff": True,
            },
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "captain@airport.com")
        self.assertTrue(self.user.check_password(NEW_PASSWORD))
        self.assertFalse(self.user.is_staff)

    def test_weak_new_password_is_rejected(self) -> None:
        for password in ("12345678", EMAIL):
            with self.subTest(password):
                response = self.client.patch(
                    PROFILE_URL, {"password": password}
                )
                self.assertEqual(
                    response.status_code, status.HTTP_400_BAD_REQUEST
                )

        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(PASSWORD))
