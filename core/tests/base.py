from unittest import TestResult

from django.core.cache import cache
from rest_framework.test import APITestCase


class ApiTestCase(APITestCase):
    """Start every test with unused request limits."""

    def run(self, result: TestResult | None = None) -> TestResult | None:
        cache.clear()
        return super().run(result)
