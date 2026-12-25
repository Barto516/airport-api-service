from django.apps import apps
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from airport.models import Flight, Order, Ticket
from airport.tests.samples import (
    sample_airplane,
    sample_airport,
    sample_crew,
    sample_flight,
    sample_route,
    sample_ticket,
    sample_user,
)


class AdminTests(TestCase):
    def setUp(self) -> None:
        self.admin = get_user_model().objects.create_superuser(
            "admin@airport.com", "test-pass"
        )
        self.client.force_login(self.admin)
        self.flight = sample_flight()
        self.crew = sample_crew()
        self.ticket = sample_ticket(self.flight, sample_user())

    def test_pages_of_all_models_open(self) -> None:
        for model in apps.get_app_config("airport").get_models():
            if model is Ticket:
                continue

            name = f"admin:airport_{model._meta.model_name}"
            instance = model.objects.first()
            urls = {
                "list": reverse(f"{name}_changelist"),
                "search": reverse(f"{name}_changelist") + "?q=a",
                "add": reverse(f"{name}_add"),
                "change": reverse(f"{name}_change", args=[instance.pk]),
            }
            for page, url in urls.items():
                with self.subTest(model=model.__name__, page=page):
                    self.assertEqual(self.client.get(url).status_code, 200)

    def test_number_of_queries_does_not_grow_on_flight_list(self) -> None:
        url = reverse("admin:airport_flight_changelist")
        self.client.get(url)
        with self.assertNumQueries(6):
            self.client.get(url)

        for number in range(5):
            sample_flight(sample_route(sample_airport(f"Airport {number}")))

        with self.assertNumQueries(6):
            self.client.get(url)

    def test_flight_with_busy_airplane_or_crew_is_not_saved(self) -> None:
        self.flight.crew.add(self.crew)
        url = reverse("admin:airport_flight_add")
        payload = {
            "route": self.flight.route.id,
            "airplane": sample_airplane().id,
            "crew": [sample_crew("Bessie", "Coleman").id],
            "departure_time_0": "2030-06-01",
            "departure_time_1": "11:00",
            "arrival_time_0": "2030-06-01",
            "arrival_time_1": "12:00",
        }

        busy_airplane = self.client.post(
            url, {**payload, "airplane": self.flight.airplane.id}
        )
        busy_crew = self.client.post(url, {**payload, "crew": [self.crew.id]})
        self.assertContains(busy_airplane, "already on another flight")
        self.assertContains(busy_crew, "Amelia Earhart")
        self.assertEqual(Flight.objects.count(), 1)

        self.client.post(url, payload)
        self.assertEqual(Flight.objects.count(), 2)

    def test_order_with_wrong_seat_is_not_saved(self) -> None:
        def add_order(row: int, seat: int) -> None:
            self.client.post(
                reverse("admin:airport_order_add"),
                {
                    "user": self.admin.id,
                    "tickets-TOTAL_FORMS": 1,
                    "tickets-INITIAL_FORMS": 0,
                    "tickets-0-row": row,
                    "tickets-0-seat": seat,
                    "tickets-0-flight": self.flight.id,
                },
            )

        add_order(row=1, seat=1)
        add_order(row=99, seat=1)
        self.assertFalse(Order.objects.filter(user=self.admin).exists())

        add_order(row=1, seat=2)
        self.assertEqual(Order.objects.filter(user=self.admin).count(), 1)
