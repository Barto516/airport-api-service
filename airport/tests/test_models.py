from collections.abc import Callable

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase

from airport.models import Flight, Order, Ticket
from airport.tests.samples import (
    sample_airplane,
    sample_airport,
    sample_city,
    sample_crew,
    sample_flight,
    sample_route,
    sample_ticket,
    sample_user,
)


class ModelTextTests(TestCase):
    def test_models_have_readable_names(self) -> None:
        flight = sample_flight()
        ticket = sample_ticket(flight, sample_user(), row=2, seat=3)
        texts = {
            sample_city(): "Warsaw, Poland",
            sample_airport(): "Chopin",
            flight.route: "Chopin - El Prat",
            flight.airplane: "SP-LRA",
            flight.airplane.airplane_type: "Boeing 787",
            flight: "Chopin - El Prat (2030-06-01 10:00)",
            sample_crew(): "Amelia Earhart",
            ticket: "Row 2, seat 3",
            ticket.order: f"Order #{ticket.order.id}",
        }

        for instance, text in texts.items():
            with self.subTest(type(instance).__name__):
                self.assertEqual(str(instance), text)

    def test_airplane_capacity(self) -> None:
        airplane = sample_airplane(rows=20, seats_in_row=6)

        self.assertEqual(airplane.capacity, 120)


class DatabaseRulesTests(TestCase):
    def assert_rejected_by_database(self, create: Callable) -> None:
        with self.assertRaises(IntegrityError), transaction.atomic():
            create()

    def test_route_rules(self) -> None:
        airport = sample_airport()
        other = sample_airport("Okecie")
        sample_route(airport, other)
        wrong_routes = {
            "same airport twice": lambda: sample_route(airport, airport),
            "duplicate": lambda: sample_route(airport, other),
            "zero distance": lambda: sample_route(other, airport, distance=0),
        }

        for name, create in wrong_routes.items():
            with self.subTest(name):
                self.assert_rejected_by_database(create)

        sample_route(other, airport)

    def test_flight_must_arrive_after_departure(self) -> None:
        flight = sample_flight()

        for hours in (0, -1):
            with self.subTest(hours=hours):
                self.assert_rejected_by_database(
                    lambda: sample_flight(
                        flight.route, flight.airplane, hours=hours
                    )
                )

    def test_airplane_must_have_seats(self) -> None:
        for size in ({"rows": 0}, {"seats_in_row": 0}):
            with self.subTest(size):
                self.assert_rejected_by_database(
                    lambda: sample_airplane(**size)
                )

    def test_seat_can_be_sold_once_per_flight(self) -> None:
        user = sample_user()
        flight = sample_flight()
        next_flight = sample_flight(sample_route(sample_airport("Balice")))
        sample_ticket(flight, user, row=1, seat=1)

        self.assert_rejected_by_database(
            lambda: sample_ticket(flight, user, row=1, seat=1)
        )
        sample_ticket(next_flight, user, row=1, seat=1)

    def test_flight_with_tickets_cannot_be_deleted(self) -> None:
        ticket = sample_ticket(sample_flight(), sample_user())

        with self.assertRaises(ProtectedError):
            ticket.flight.delete()

        self.assertTrue(Ticket.objects.filter(id=ticket.id).exists())

    def test_objects_used_by_flight_cannot_be_deleted(self) -> None:
        flight = sample_flight()
        city = flight.route.source.closest_big_city

        for instance in (
            flight.airplane,
            flight.airplane.airplane_type,
            flight.route,
            flight.route.source,
            city,
            city.country,
        ):
            with self.subTest(type(instance).__name__):
                with self.assertRaises(ProtectedError):
                    instance.delete()

        self.assertTrue(Flight.objects.filter(id=flight.id).exists())

    def test_deleting_order_deletes_its_tickets(self) -> None:
        ticket = sample_ticket(sample_flight(), sample_user())

        ticket.order.delete()

        self.assertFalse(Ticket.objects.exists())


class TicketSeatTests(TestCase):
    def test_seat_must_exist_in_airplane(self) -> None:
        airplane = sample_airplane(rows=10, seats_in_row=6)
        flight = sample_flight(airplane=airplane)
        order = Order.objects.create(user=sample_user())

        Ticket(flight=flight, order=order, row=10, seat=6).full_clean()
        wrong_seats = ((11, 1, "row"), (1, 7, "seat"), (0, 1, "row"))
        for row, seat, field in wrong_seats:
            with self.subTest(row=row, seat=seat):
                with self.assertRaises(ValidationError) as context:
                    Ticket(
                        flight=flight, order=order, row=row, seat=seat
                    ).full_clean()
                self.assertIn(field, context.exception.message_dict)
