import shutil
import tempfile
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from PIL import Image
from rest_framework import status
from rest_framework.response import Response

from airport.models import Airplane
from airport.serializers.airplanes import AirplaneImageSerializer
from airport.tests.samples import sample_airplane, sample_flight, sample_user
from core.tests.base import ApiTestCase

MEDIA_ROOT = tempfile.mkdtemp()


def image_file(
    name: str = "Photo.PNG", image_format: str = "PNG"
) -> SimpleUploadedFile:
    content = BytesIO()
    Image.new("RGB", (10, 10), "navy").save(content, image_format)
    return SimpleUploadedFile(name, content.getvalue())


@override_settings(MEDIA_ROOT=MEDIA_ROOT)
class AirplaneImageTests(ApiTestCase):
    @classmethod
    def tearDownClass(cls) -> None:
        super().tearDownClass()
        shutil.rmtree(MEDIA_ROOT, ignore_errors=True)

    def setUp(self) -> None:
        self.airplane = sample_airplane("Boeing 737 SP-LRA")
        self.url = reverse(
            "airport:airplane-upload-image", args=[self.airplane.id]
        )
        self.client.force_authenticate(
            sample_user("admin@airport.com", is_staff=True)
        )

    def upload(self, image: SimpleUploadedFile) -> Response:
        return self.client.post(self.url, {"image": image}, format="multipart")

    def test_uploaded_image_is_saved_and_shown(self) -> None:
        response = self.upload(image_file())

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.airplane.refresh_from_db()
        self.assertRegex(
            self.airplane.image.name,
            r"^uploads/airplanes/boeing-737-sp-lra-[0-9a-f-]{36}\.png$",
        )
        self.assertTrue(Path(self.airplane.image.path).exists())

        image_url = f"http://testserver/media/{self.airplane.image.name}"
        flight = sample_flight(airplane=self.airplane)
        airplanes = self.client.get(reverse("airport:airplane-list"))
        flight_detail = self.client.get(
            reverse("airport:flight-detail", args=[flight.id])
        )
        self.assertEqual(airplanes.data["results"][0]["image"], image_url)
        self.assertEqual(flight_detail.data["airplane"]["image"], image_url)

    def test_new_image_replaces_old_file(self) -> None:
        self.upload(image_file())
        self.airplane.refresh_from_db()
        old_path = Path(self.airplane.image.path)

        self.upload(image_file("new.jpg", "JPEG"))

        self.airplane.refresh_from_db()
        self.assertFalse(old_path.exists())
        self.assertTrue(Path(self.airplane.image.path).exists())

    def test_only_admin_can_upload_image(self) -> None:
        self.client.force_authenticate(sample_user())
        self.assertEqual(
            self.upload(image_file()).status_code, status.HTTP_403_FORBIDDEN
        )

        self.client.force_authenticate(None)
        self.assertEqual(
            self.upload(image_file()).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_wrong_files_are_rejected(self) -> None:
        files = {
            "not an image": SimpleUploadedFile("photo.png", b"<script>"),
            "empty file": SimpleUploadedFile("photo.png", b""),
            "wrong format": image_file("photo.gif", "GIF"),
            "wrong extension": image_file("photo.html"),
            "TIFF named as PNG": image_file("photo.png", "TIFF"),
        }

        for name, wrong_file in files.items():
            with self.subTest(name):
                response = self.upload(wrong_file)
                self.assertEqual(
                    response.status_code, status.HTTP_400_BAD_REQUEST
                )

        missing = self.client.post(self.url, {}, format="multipart")
        self.assertEqual(missing.status_code, status.HTTP_400_BAD_REQUEST)
        self.airplane.refresh_from_db()
        self.assertFalse(self.airplane.image)

    def test_allowed_formats(self) -> None:
        for name, image_format in (
            ("photo.jpg", "JPEG"),
            ("photo.jpeg", "JPEG"),
            ("photo.png", "PNG"),
            ("photo.webp", "WEBP"),
        ):
            with self.subTest(name):
                self.assertEqual(
                    self.upload(image_file(name, image_format)).status_code,
                    status.HTTP_200_OK,
                )

    def test_too_big_image_is_rejected(self) -> None:
        with patch.object(AirplaneImageSerializer, "MAX_SIZE_MB", 0):
            response = self.upload(image_file())

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("larger", str(response.data["image"][0]))

    def test_image_is_ignored_when_airplane_is_created(self) -> None:
        response = self.client.post(
            reverse("airport:airplane-list"),
            {
                "name": "SP-LIA",
                "rows": 10,
                "seats_in_row": 6,
                "airplane_type": self.airplane.airplane_type.id,
                "image": image_file(),
            },
            format="multipart",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertFalse(Airplane.objects.get(name="SP-LIA").image)
