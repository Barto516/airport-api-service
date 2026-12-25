from django.urls import reverse
from rest_framework import status
from rest_framework.response import Response

from airport.tests.samples import sample_user
from core.tests.base import ApiTestCase

ADMIN_LOGIN_URL = reverse("admin:login")
BROWSABLE_LOGIN_URL = reverse("rest_framework:login")
TOKEN_URL = reverse("user:token")
EMAIL = "admin@airport.com"
PASSWORD = "test-pass"


class LoginLimitTests(ApiTestCase):
    def setUp(self) -> None:
        self.admin = sample_user(EMAIL, is_staff=True)

    def log_in(
        self, password: str, email: str = EMAIL, url: str = ADMIN_LOGIN_URL
    ) -> Response:
        return self.client.post(url, {"username": email, "password": password})

    def test_login_forms_are_blocked_after_5_wrong_passwords(self) -> None:
        for url in (ADMIN_LOGIN_URL, BROWSABLE_LOGIN_URL):
            with self.subTest(url):
                email = f"{len(url)}@airport.com"
                sample_user(email, is_staff=True)
                for _ in range(5):
                    self.log_in("wrong", email, url)

                response = self.log_in(PASSWORD, email, url)

                self.assertEqual(
                    response.status_code, status.HTTP_429_TOO_MANY_REQUESTS
                )
                self.assertNotIn("_auth_user_id", self.client.session)

    def test_changing_letter_case_does_not_give_more_attempts(self) -> None:
        for email in (EMAIL, "Admin@airport.com", "ADMIN@airport.com") * 2:
            response = self.log_in("wrong", email)

        self.assertEqual(
            response.status_code, status.HTTP_429_TOO_MANY_REQUESTS
        )

    def test_block_works_also_for_tokens(self) -> None:
        for _ in range(5):
            self.log_in("wrong")

        response = self.client.post(
            TOKEN_URL, {"email": EMAIL, "password": PASSWORD}
        )

        self.assertNotIn("access", response.data)
        self.assertEqual(
            response.status_code, status.HTTP_429_TOO_MANY_REQUESTS
        )

    def test_wrong_passwords_for_tokens_block_login_forms(self) -> None:
        for _ in range(5):
            self.client.post(TOKEN_URL, {"email": EMAIL, "password": "wrong"})

        self.assertEqual(
            self.log_in(PASSWORD).status_code,
            status.HTTP_429_TOO_MANY_REQUESTS,
        )

    def test_other_user_is_not_blocked(self) -> None:
        sample_user("other@airport.com", is_staff=True)
        for _ in range(5):
            self.log_in("wrong")

        response = self.log_in(PASSWORD, "other@airport.com")

        self.assertEqual(response.status_code, status.HTTP_302_FOUND)

    def test_successful_login_resets_attempts(self) -> None:
        for _ in range(2):
            for _ in range(4):
                self.log_in("wrong")
            self.assertEqual(
                self.log_in(PASSWORD).status_code, status.HTTP_302_FOUND
            )
            self.client.logout()
