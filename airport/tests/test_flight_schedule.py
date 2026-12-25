from datetime import timedelta
from unittest.mock import patch

from django.db import IntegrityError, transaction
from django.urls import reverse
from rest_framework import status
from rest_framework.response import Response

from airport.models import Airplane, Crew, Flight
from airport.serializers.flights import FlightSerializer
from airport.tests.samples import (
    DEPARTURE,
    sample_airplane,
    sample_crew,
    sample_flight,
    sample_user,
)
from core.tests.base import ApiTestCase

FLIGHTS_URL = reverse("airport:flight-list")


class FlightScheduleTests(ApiTestCase):
    """The existing flight takes off at 10:00 and lands at 13:00."""

    # Start and end of the other flight, in hours from 10:00
    OVERLAPPING = {
        "the same time": (0, 3),
        "starts before landing": (2, 5),
        "ends after takeoff": (-2, 1),
        "inside": (1, 2),
        "around": (-1, 4),
    }
    SEPARATE = {
        "ends at takeoff": (-2, 0),
        "starts at landing": (3, 5),
        "next day": (24, 27),
    }

    def setUp(self) -> None:
        self.client.force_authenticate(sample_user(is_staff=True))
        self.pilot = sample_crew()
        self.flight = sample_flight()
        self.flight.crew.add(self.pilot)

    def create_flight(
        self,
        hours: tuple[int, int],
        airplane: Airplane | None = None,
        crew: Crew | None = None,
    ) -> Response:
        start, end = hours
        return self.client.post(
            FLIGHTS_URL,
            {
                "route": self.flight.route.id,
                "airplane": (airplane or sample_airplane()).id,
                "crew": [(crew or sample_crew("Bessie", "Coleman")).id],
                "departure_time": DEPARTURE + timedelta(hours=start),
                "arrival_time": DEPARTURE + timedelta(hours=end),
            },
        )

    def update_flight(self, flight: Flight, **changes) -> Response:
        return self.client.patch(
            reverse("airport:flight-detail", args=[flight.id]), changes
        )

    def test_airplane_cannot_be_on_two_flights_at_once(self) -> None:
        for name, hours in self.OVERLAPPING.items():
            with self.subTest(name):
                response = self.create_flight(hours, self.flight.airplane)
                self.assertEqual(
                    response.status_code, status.HTTP_400_BAD_REQUEST
                )
                self.assertIn("airplane", str(response.data))

        self.assertEqual(Flight.objects.count(), 1)

    def test_airplane_can_have_separate_flights(self) -> None:
        for name, hours in self.SEPARATE.items():
            with self.subTest(name):
                response = self.create_flight(hours, self.flight.airplane)
                self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_crew_member_cannot_be_on_two_flights_at_once(self) -> None:
        for name, hours in self.OVERLAPPING.items():
            with self.subTest(name):
                response = self.create_flight(hours, crew=self.pilot)
                self.assertEqual(
                    response.status_code, status.HTTP_400_BAD_REQUEST
                )
                self.assertIn("Amelia Earhart", response.data["crew"][0])

        self.assertEqual(Flight.objects.count(), 1)

    def test_crew_member_can_have_separate_flights(self) -> None:
        for name, hours in self.SEPARATE.items():
            with self.subTest(name):
                response = self.create_flight(hours, crew=self.pilot)
                self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_changed_flight_is_checked_too(self) -> None:
        same_airplane = sample_flight(
            self.flight.route,
            self.flight.airplane,
            DEPARTURE + timedelta(days=1),
        )
        same_pilot = sample_flight(
            self.flight.route, departure_time=DEPARTURE + timedelta(days=2)
        )
        same_pilot.crew.add(self.pilot)
        conflict = {
            "departure_time": DEPARTURE,
            "arrival_time": DEPARTURE + timedelta(hours=1),
        }

        for flight in (same_airplane, same_pilot):
            response = self.update_flight(flight, **conflict)
            self.assertEqual(
                response.status_code, status.HTTP_400_BAD_REQUEST
            )

    def test_flight_does_not_conflict_with_itself(self) -> None:
        response = self.update_flight(
            self.flight,
            arrival_time=DEPARTURE + timedelta(hours=4),
            crew=[self.pilot.id],
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_database_rejects_overlapping_flights(self) -> None:
        with self.assertRaises(IntegrityError), transaction.atomic():
            sample_flight(self.flight.route, self.flight.airplane)

    def test_conflict_found_only_by_database_returns_409(self) -> None:
        with patch.object(FlightSerializer, "check_instance"):
            response = self.create_flight((0, 3), self.flight.airplane)

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
