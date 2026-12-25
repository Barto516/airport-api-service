from datetime import timedelta

from django.urls import reverse
from django.utils import timezone
from rest_framework import status

from airport.models import AirplaneType
from airport.tests.samples import (
    DEPARTURE,
    sample_airplane,
    sample_airport,
    sample_flight,
    sample_route,
    sample_ticket,
    sample_user,
)
from core.tests.base import ApiTestCase

AIRPORTS_URL = reverse("airport:airport-list")
ROUTES_URL = reverse("airport:route-list")
AIRPLANES_URL = reverse("airport:airplane-list")
FLIGHTS_URL = reverse("airport:flight-list")


class FilterTests(ApiTestCase):
    def setUp(self) -> None:
        self.user = sample_user()
        self.client.force_authenticate(self.user)
        self.chopin = sample_airport("Chopin", "Warsaw", "Poland")
        self.balice = sample_airport("Balice", "Krakow", "Poland")
        self.gardermoen = sample_airport("Gardermoen", "Oslo", "Norway")

    def assert_found(self, url: str, params: dict, expected: list) -> None:
        response = self.client.get(url, params)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertCountEqual(
            [result["id"] for result in response.data["results"]],
            [instance.id for instance in expected],
        )

    def test_filter_airports(self) -> None:
        for params, expected in (
            ({"city": "WARS"}, [self.chopin]),
            ({"country": "pol"}, [self.chopin, self.balice]),
            ({"country": "poland", "city": "oslo"}, []),
        ):
            with self.subTest(params):
                self.assert_found(AIRPORTS_URL, params, expected)

    def test_filter_routes_and_flights_by_airport_or_city(self) -> None:
        to_oslo = sample_route(self.chopin, self.gardermoen)
        to_warsaw = sample_route(self.gardermoen, self.chopin)
        airplane = sample_airplane()
        flight_to_oslo = sample_flight(to_oslo, airplane)
        flight_to_warsaw = sample_flight(to_warsaw, airplane)

        for params, route, flight in (
            ({"source": "warsaw"}, to_oslo, flight_to_oslo),
            ({"source": "GARDER"}, to_warsaw, flight_to_warsaw),
            ({"destination": "oslo"}, to_oslo, flight_to_oslo),
            ({"destination": "chop"}, to_warsaw, flight_to_warsaw),
        ):
            with self.subTest(params):
                self.assert_found(ROUTES_URL, params, [route])
                self.assert_found(FLIGHTS_URL, params, [flight])

        nothing = {"source": "warsaw", "destination": "warsaw"}
        self.assert_found(ROUTES_URL, nothing, [])
        self.assert_found(FLIGHTS_URL, nothing, [])

    def test_filter_airplanes_by_type(self) -> None:
        boeing = sample_airplane()
        airbus = sample_airplane("SP-LIA")
        airbus.airplane_type = AirplaneType.objects.create(name="Airbus A320")
        airbus.save()

        self.assert_found(
            AIRPLANES_URL, {"airplane_type": airbus.airplane_type.id}, [airbus]
        )
        self.assert_found(AIRPLANES_URL, {}, [boeing, airbus])

    def test_filter_flights_by_date(self) -> None:
        route = sample_route()
        airplane = sample_airplane()
        first = sample_flight(route, airplane)
        sample_flight(route, airplane, DEPARTURE + timedelta(days=1))

        self.assert_found(FLIGHTS_URL, {"date": "2030-06-01"}, [first])
        self.assert_found(FLIGHTS_URL, {"date": "2030-06-05"}, [])

    def test_filter_flights_that_can_be_booked(self) -> None:
        route = sample_route()
        tiny_airplane = sample_airplane(rows=1, seats_in_row=1)
        free = sample_flight(route, tiny_airplane)
        full = sample_flight(route, tiny_airplane)
        sample_ticket(full, self.user)
        departed = sample_flight(
            route, tiny_airplane, timezone.now() - timedelta(hours=1)
        )

        self.assert_found(FLIGHTS_URL, {"available": True}, [free])
        self.assert_found(
            FLIGHTS_URL, {"available": False}, [free, full, departed]
        )

    def test_wrong_filter_values_are_rejected(self) -> None:
        for url, params in (
            (FLIGHTS_URL, {"date": "tomorrow"}),
            (FLIGHTS_URL, {"date": "2030-13-45"}),
            (AIRPLANES_URL, {"airplane_type": "boeing"}),
            (AIRPLANES_URL, {"airplane_type": 999999}),
        ):
            with self.subTest(params):
                response = self.client.get(url, params)
                self.assertEqual(
                    response.status_code, status.HTTP_400_BAD_REQUEST
                )

    def test_filters_do_not_affect_single_flight(self) -> None:
        flight = sample_flight()
        url = reverse("airport:flight-detail", args=[flight.id])
        params = "?available=true&source=nowhere"

        self.assertEqual(
            self.client.get(url + params).status_code, status.HTTP_200_OK
        )
        self.client.force_authenticate(
            sample_user("admin@airport.com", is_staff=True)
        )
        self.assertEqual(
            self.client.patch(url + params, {}).status_code,
            status.HTTP_200_OK,
        )
