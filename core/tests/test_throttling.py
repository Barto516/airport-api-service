from django.urls import reverse
from rest_framework import status

from airport.tests.samples import sample_user
from core.tests.base import ApiTestCase

LOGIN_URL = reverse("user:token")
REGISTER_URL = reverse("user:register")
VERIFY_URL = reverse("user:token-verify")
PROFILE_URL = reverse("user:profile")


class ThrottlingTests(ApiTestCase):
    def count_allowed_requests(self, url: str, **kwargs) -> int:
        for number in range(200):
            response = self.client.post(url, {}, **kwargs)
            if response.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
                return number

        return 200

    def test_anonymous_user_can_send_20_requests(self) -> None:
        self.assertEqual(self.count_allowed_requests(VERIFY_URL), 20)

    def test_login_and_registration_share_5_attempts(self) -> None:
        self.assertEqual(self.count_allowed_requests(LOGIN_URL), 5)
        self.assertEqual(self.count_allowed_requests(REGISTER_URL), 0)

    def test_fake_ip_address_does_not_reset_login_limit(self) -> None:
        for number in range(5):
            self.client.post(
                LOGIN_URL, {}, headers={"x-forwarded-for": f"10.0.0.{number}"}
            )

        response = self.client.post(
            LOGIN_URL, {}, headers={"x-forwarded-for": "10.0.0.99"}
        )

        self.assertEqual(
            response.status_code, status.HTTP_429_TOO_MANY_REQUESTS
        )

    def test_logged_in_user_can_send_100_requests(self) -> None:
        self.client.force_authenticate(sample_user())

        codes = [
            self.client.get(PROFILE_URL).status_code for _ in range(101)
        ]

        self.assertEqual(codes[:100], [status.HTTP_200_OK] * 100)
        self.assertEqual(codes[100], status.HTTP_429_TOO_MANY_REQUESTS)
