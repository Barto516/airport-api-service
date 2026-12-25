from datetime import timedelta

from django.urls import reverse
from rest_framework import status
from rest_framework.response import Response

from airport.models import (
    Airplane,
    AirplaneType,
    Airport,
    City,
    Country,
    Crew,
    Flight,
    Route,
)
from airport.tests.samples import (
    DEPARTURE,
    sample_airplane,
    sample_airport,
    sample_city,
    sample_crew,
    sample_flight,
    sample_route,
    sample_ticket,
    sample_user,
)
from core.tests.base import ApiTestCase

MODELS = (
    Country,
    City,
    Airport,
    Route,
    AirplaneType,
    Airplane,
    Crew,
    Flight,
)


def list_url(model: type) -> str:
    return reverse(f"airport:{model._meta.model_name}-list")


def detail_url(instance: object) -> str:
    name = f"airport:{instance._meta.model_name}-detail"
    return reverse(name, args=[instance.pk])


class AccessTests(ApiTestCase):
    def setUp(self) -> None:
        self.flight = sample_flight()
        sample_crew()

    def get_responses(self, model: type) -> dict[str, Response]:
        instance_url = detail_url(model.objects.first())
        return {
            "list": self.client.get(list_url(model)),
            "retrieve": self.client.get(instance_url),
            "create": self.client.post(list_url(model), {}),
            "update": self.client.put(instance_url, {}),
            "partial_update": self.client.patch(instance_url, {}),
            "delete": self.client.delete(instance_url),
        }

    def test_anonymous_user_has_no_access(self) -> None:
        for model in MODELS:
            for action, response in self.get_responses(model).items():
                with self.subTest(model=model.__name__, action=action):
                    self.assertEqual(
                        response.status_code, status.HTTP_401_UNAUTHORIZED
                    )

    def test_regular_user_can_only_read(self) -> None:
        self.client.force_authenticate(sample_user())

        for model in MODELS:
            for action, response in self.get_responses(model).items():
                expected = (
                    status.HTTP_200_OK
                    if action in ("list", "retrieve")
                    else status.HTTP_403_FORBIDDEN
                )
                with self.subTest(model=model.__name__, action=action):
                    self.assertEqual(response.status_code, expected)


class AdminApiTests(ApiTestCase):
    def setUp(self) -> None:
        self.client.force_authenticate(sample_user(is_staff=True))

    def assert_bad_request(self, response: Response, field: str) -> None:
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn(field, response.data)

    def test_create_update_and_delete_every_resource(self) -> None:
        city = sample_city()
        airports = [sample_airport(name) for name in ("Chopin", "Modlin")]
        airplane = sample_airplane()
        crew = sample_crew()
        payloads = {
            Country: ({"name": "Norway"}, {"name": "Iceland"}),
            City: (
                {"name": "Oslo", "country": city.country.id},
                {"name": "Bergen"},
            ),
            Airport: (
                {"name": "Okecie", "closest_big_city": city.id},
                {"name": "Radom"},
            ),
            Route: (
                {
                    "source": airports[0].id,
                    "destination": airports[1].id,
                    "distance": 40,
                },
                {"distance": 45},
            ),
            AirplaneType: ({"name": "Airbus A320"}, {"name": "Airbus A350"}),
            Airplane: (
                {
                    "name": "SP-LIA",
                    "rows": 30,
                    "seats_in_row": 6,
                    "airplane_type": airplane.airplane_type.id,
                },
                {"rows": 28},
            ),
            Crew: (
                {"first_name": "Bessie", "last_name": "Coleman"},
                {"last_name": "Smith"},
            ),
            Flight: (
                {
                    "route": sample_route().id,
                    "airplane": airplane.id,
                    "departure_time": DEPARTURE,
                    "arrival_time": DEPARTURE + timedelta(hours=1),
                    "crew": [crew.id],
                },
                {"arrival_time": DEPARTURE + timedelta(hours=2)},
            ),
        }

        for model, (payload, changes) in payloads.items():
            with self.subTest(model.__name__):
                created = self.client.post(list_url(model), payload)
                self.assertEqual(created.status_code, status.HTTP_201_CREATED)

                instance = model.objects.get(id=created.data["id"])
                updated = self.client.patch(detail_url(instance), changes)
                self.assertEqual(updated.status_code, status.HTTP_200_OK)
                instance.refresh_from_db()
                for field, value in changes.items():
                    self.assertEqual(getattr(instance, field), value)

                deleted = self.client.delete(detail_url(instance))
                self.assertEqual(
                    deleted.status_code, status.HTTP_204_NO_CONTENT
                )
                self.assertFalse(model.objects.filter(id=instance.id).exists())

    def test_used_object_cannot_be_deleted(self) -> None:
        flight = sample_flight()

        response = self.client.delete(detail_url(flight.airplane))

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertIn("in use", response.data["detail"])
        flight.airplane.refresh_from_db()

    def test_duplicates_are_rejected(self) -> None:
        route = sample_route()
        payloads = {
            Country: {"name": "Poland"},
            City: {
                "name": "Warsaw",
                "country": Country.objects.get(name="Poland").id,
            },
            Route: {
                "source": route.source.id,
                "destination": route.destination.id,
                "distance": 1,
            },
        }

        for model, payload in payloads.items():
            with self.subTest(model.__name__):
                response = self.client.post(list_url(model), payload)
                self.assertEqual(
                    response.status_code, status.HTTP_400_BAD_REQUEST
                )

    def test_route_needs_two_different_airports(self) -> None:
        route = sample_route()
        source_id = route.source.id

        created = self.client.post(
            list_url(Route),
            {"source": source_id, "destination": source_id, "distance": 10},
        )
        updated = self.client.patch(
            detail_url(route), {"destination": source_id}
        )

        self.assert_bad_request(created, "destination")
        self.assert_bad_request(updated, "destination")

    def test_flight_must_arrive_after_departure(self) -> None:
        flight = sample_flight()
        payload = {
            "route": flight.route.id,
            "airplane": flight.airplane.id,
            "departure_time": DEPARTURE,
            "arrival_time": DEPARTURE,
            "crew": [],
        }

        self.assert_bad_request(
            self.client.post(list_url(Flight), payload), "arrival_time"
        )
        self.assert_bad_request(
            self.client.patch(
                detail_url(flight),
                {"departure_time": flight.arrival_time + timedelta(hours=1)},
            ),
            "arrival_time",
        )

    def test_numbers_must_be_in_range(self) -> None:
        route = sample_route()
        airplane = sample_airplane()

        for instance, field, values in (
            (route, "distance", (0, -1)),
            (airplane, "rows", (0, -1, 201)),
            (airplane, "seats_in_row", (0, -1, 21)),
        ):
            for value in values:
                with self.subTest(field=field, value=value):
                    self.assert_bad_request(
                        self.client.patch(
                            detail_url(instance), {field: value}
                        ),
                        field,
                    )


class SoldSeatsTests(ApiTestCase):
    def setUp(self) -> None:
        self.client.force_authenticate(sample_user(is_staff=True))
        self.airplane = sample_airplane(rows=10, seats_in_row=6)
        self.flight = sample_flight(airplane=self.airplane)
        sample_ticket(
            self.flight, sample_user("buyer@airport.com"), row=8, seat=4
        )

    def test_airplane_cannot_lose_sold_seats(self) -> None:
        for changes in ({"rows": 7}, {"seats_in_row": 3}):
            with self.subTest(changes):
                response = self.client.patch(
                    detail_url(self.airplane), changes
                )
                self.assertEqual(
                    response.status_code, status.HTTP_400_BAD_REQUEST
                )

        allowed = self.client.patch(
            detail_url(self.airplane), {"rows": 8, "seats_in_row": 4}
        )
        self.assertEqual(allowed.status_code, status.HTTP_200_OK)

    def test_flight_cannot_get_too_small_airplane(self) -> None:
        for size, expected in (
            ({"rows": 7}, status.HTTP_400_BAD_REQUEST),
            ({"seats_in_row": 3}, status.HTTP_400_BAD_REQUEST),
            ({"rows": 8, "seats_in_row": 4}, status.HTTP_200_OK),
        ):
            with self.subTest(size):
                response = self.client.patch(
                    detail_url(self.flight),
                    {"airplane": sample_airplane(**size).id},
                )
                self.assertEqual(response.status_code, expected)


class ReadApiTests(ApiTestCase):
    def setUp(self) -> None:
        self.user = sample_user()
        self.client.force_authenticate(self.user)
        self.flight = sample_flight()

    def get_only_result(self, model: type) -> dict:
        response = self.client.get(list_url(model))
        self.assertEqual(response.data["count"], 1)
        return response.data["results"][0]

    def test_airplane_shows_type_and_capacity(self) -> None:
        self.assertEqual(
            self.get_only_result(Airplane),
            {
                "id": self.flight.airplane.id,
                "name": "SP-LRA",
                "rows": 10,
                "seats_in_row": 6,
                "capacity": 60,
                "airplane_type": "Boeing 787",
                "image": None,
            },
        )

    def test_route_list_shows_airports_and_cities(self) -> None:
        self.assertEqual(
            self.get_only_result(Route),
            {
                "id": self.flight.route.id,
                "source": "Chopin",
                "source_city": "Warsaw",
                "destination": "El Prat",
                "destination_city": "Barcelona",
                "distance": 1870,
            },
        )

    def test_flight_list_shows_available_tickets(self) -> None:
        sample_ticket(self.flight, self.user, row=1, seat=1)
        sample_ticket(self.flight, self.user, row=1, seat=2)

        self.assertEqual(
            self.get_only_result(Flight),
            {
                "id": self.flight.id,
                "source": "Chopin",
                "source_city": "Warsaw",
                "destination": "El Prat",
                "destination_city": "Barcelona",
                "airplane": "SP-LRA",
                "departure_time": "2030-06-01T10:00:00Z",
                "arrival_time": "2030-06-01T13:00:00Z",
                "tickets_available": 58,
            },
        )

    def test_flight_detail_shows_related_objects_and_taken_seats(
        self,
    ) -> None:
        crew = sample_crew()
        self.flight.crew.add(crew)
        sample_ticket(self.flight, self.user, row=2, seat=5)

        response = self.client.get(detail_url(self.flight))

        self.assertEqual(
            response.data["route"]["destination"],
            {
                "id": self.flight.route.destination.id,
                "name": "El Prat",
                "closest_big_city": "Barcelona",
                "country": "Spain",
            },
        )
        self.assertEqual(response.data["airplane"]["capacity"], 60)
        self.assertEqual(
            response.data["crew"],
            [
                {
                    "id": crew.id,
                    "first_name": "Amelia",
                    "last_name": "Earhart",
                    "full_name": "Amelia Earhart",
                }
            ],
        )
        self.assertEqual(response.data["taken_seats"], [{"row": 2, "seat": 5}])
        self.assertEqual(response.data["tickets_available"], 59)

    def test_lists_are_paginated(self) -> None:
        Crew.objects.bulk_create(
            Crew(first_name="Pilot", last_name=str(number))
            for number in range(105)
        )

        first_page = self.client.get(list_url(Crew))
        small_page = self.client.get(list_url(Crew), {"page_size": 5})
        big_page = self.client.get(list_url(Crew), {"page_size": 1000})

        self.assertEqual(first_page.data["count"], 105)
        self.assertEqual(len(first_page.data["results"]), 20)
        self.assertIsNotNone(first_page.data["next"])
        self.assertEqual(len(small_page.data["results"]), 5)
        self.assertEqual(len(big_page.data["results"]), 100)

    def test_number_of_queries_does_not_grow(self) -> None:
        for number in range(5):
            airport = sample_airport(
                f"Airport {number}", f"City {number}", f"Country {number}"
            )
            sample_flight(sample_route(airport), sample_airplane())

        for model in (City, Airport, Route, Airplane, Flight):
            with self.subTest(model.__name__), self.assertNumQueries(2):
                self.client.get(list_url(model))
        with self.assertNumQueries(3):
            self.client.get(detail_url(self.flight))
