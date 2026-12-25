from io import StringIO

from django.core.management import call_command
from django.urls import reverse
from rest_framework import status

from core.tests.base import ApiTestCase

LISTS_WITH_FILTERS = {
    "flights": {"source", "destination", "date", "available"},
    "routes": {"source", "destination"},
    "airports": {"city", "country"},
    "airplanes": {"airplane_type"},
}


class DocumentationTests(ApiTestCase):
    def test_schema_has_no_warnings(self) -> None:
        errors = StringIO()

        call_command(
            "spectacular",
            "--validate",
            "--fail-on-warn",
            stdout=StringIO(),
            stderr=errors,
        )

        self.assertEqual(errors.getvalue(), "")

    def test_every_filter_has_description(self) -> None:
        schema = self.client.get(
            reverse("schema"), {"format": "json"}
        ).json()

        for name, filters in LISTS_WITH_FILTERS.items():
            operation = schema["paths"][f"/api/airport/{name}/"]["get"]
            descriptions = {
                parameter["name"]: parameter.get("description")
                for parameter in operation["parameters"]
            }
            for filter_name in filters:
                with self.subTest(list=name, filter=filter_name):
                    self.assertTrue(descriptions[filter_name])

    def test_documentation_pages_are_public(self) -> None:
        for name in ("swagger", "redoc"):
            with self.subTest(name):
                self.assertEqual(
                    self.client.get(reverse(name)).status_code,
                    status.HTTP_200_OK,
                )
