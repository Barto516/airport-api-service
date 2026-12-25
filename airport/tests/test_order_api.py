from datetime import timedelta

from django.urls import reverse
from django.utils import timezone
from rest_framework import serializers, status

from airport.models import Order, Ticket
from airport.serializers.orders import OrderSerializer
from airport.tests.samples import (
    sample_airplane,
    sample_airport,
    sample_flight,
    sample_route,
    sample_ticket,
    sample_user,
)
from core.tests.base import ApiTestCase

ORDERS_URL = reverse("airport:order-list")


def order_url(order: Order) -> str:
    return reverse("airport:order-detail", args=[order.id])


class OrderApiTests(ApiTestCase):
    def setUp(self) -> None:
        self.user = sample_user()
        self.other_user = sample_user("other@airport.com")
        self.flight = sample_flight(
            airplane=sample_airplane(rows=10, seats_in_row=6)
        )
        self.client.force_authenticate(self.user)

    def payload(self, *seats: tuple[int, int]) -> dict:
        return {
            "tickets": [
                {"row": row, "seat": seat, "flight": self.flight.id}
                for row, seat in seats
            ]
        }

    def test_orders_require_login(self) -> None:
        self.client.force_authenticate(None)

        responses = (
            self.client.get(ORDERS_URL),
            self.client.post(ORDERS_URL, self.payload((1, 1)), format="json"),
        )

        for response in responses:
            self.assertEqual(
                response.status_code, status.HTTP_401_UNAUTHORIZED
            )
        self.assertFalse(Order.objects.exists())

    def test_create_order_with_many_tickets(self) -> None:
        payload = {**self.payload((1, 1), (10, 6)), "user": self.other_user.id}

        response = self.client.post(ORDERS_URL, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        order = Order.objects.get(id=response.data["id"])
        self.assertEqual(order.user, self.user)
        self.assertEqual(
            list(order.tickets.values_list("row", "seat", "flight")),
            [(1, 1, self.flight.id), (10, 6, self.flight.id)],
        )
        flight = self.client.get(
            reverse("airport:flight-detail", args=[self.flight.id])
        )
        self.assertEqual(flight.data["tickets_available"], 58)
        self.assertEqual(
            flight.data["taken_seats"],
            [{"row": 1, "seat": 1}, {"row": 10, "seat": 6}],
        )

    def test_wrong_orders_are_rejected(self) -> None:
        sample_ticket(self.flight, self.other_user, row=5, seat=5)
        seats_for_21 = [
            (row, seat) for row in range(1, 8) for seat in (1, 2, 3)
        ]
        payloads = {
            "row outside airplane": self.payload((11, 1)),
            "seat outside airplane": self.payload((1, 7)),
            "row zero": self.payload((0, 1)),
            "taken seat": self.payload((5, 5)),
            "one good and one taken seat": self.payload((1, 1), (5, 5)),
            "too many tickets": self.payload(*seats_for_21),
            "no tickets": {"tickets": []},
            "missing tickets": {},
            "unknown flight": {
                "tickets": [{"row": 1, "seat": 1, "flight": 0}]
            },
        }

        for name, payload in payloads.items():
            with self.subTest(name):
                response = self.client.post(ORDERS_URL, payload, format="json")
                self.assertEqual(
                    response.status_code, status.HTTP_400_BAD_REQUEST
                )
                self.assertIn("tickets", response.data)

        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(Ticket.objects.count(), 1)

    def test_same_seat_cannot_be_ordered_twice_in_one_order(self) -> None:
        response = self.client.post(
            ORDERS_URL, self.payload((2, 2), (2, 2)), format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            response.json(),
            {"tickets": ["Each seat can be ordered only once."]},
        )
        self.assertFalse(Order.objects.exists())

    def test_order_can_have_20_tickets(self) -> None:
        seats = [(row, seat) for row in range(1, 11) for seat in (1, 2)]

        response = self.client.post(
            ORDERS_URL, self.payload(*seats), format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_departed_flight_cannot_be_ordered(self) -> None:
        self.flight.departure_time = timezone.now() - timedelta(minutes=1)
        self.flight.save()

        response = self.client.post(
            ORDERS_URL, self.payload((1, 1)), format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Order.objects.exists())

    def test_seat_bought_by_two_users_at_the_same_time(self) -> None:
        first = OrderSerializer(data=self.payload((3, 3)))
        second = OrderSerializer(data=self.payload((4, 4), (3, 3)))
        self.assertTrue(first.is_valid())
        self.assertTrue(second.is_valid())

        first.save(user=self.user)
        with self.assertRaises(serializers.ValidationError) as context:
            second.save(user=self.other_user)

        self.assertIn("tickets", context.exception.detail)
        self.assertFalse(self.other_user.orders.exists())
        self.assertEqual(Ticket.objects.count(), 1)

    def test_user_sees_only_own_orders(self) -> None:
        own_order = sample_ticket(self.flight, self.user, seat=1).order
        other_order = sample_ticket(self.flight, self.other_user, seat=2).order

        orders = self.client.get(ORDERS_URL)
        own = self.client.get(order_url(own_order))
        other = self.client.get(order_url(other_order))

        self.assertEqual(orders.data["count"], 1)
        self.assertEqual(orders.data["results"][0]["id"], own_order.id)
        self.assertEqual(own.status_code, status.HTTP_200_OK)
        self.assertEqual(other.status_code, status.HTTP_404_NOT_FOUND)

    def test_order_shows_flight_details(self) -> None:
        ticket = sample_ticket(self.flight, self.user, row=2, seat=4)

        response = self.client.get(ORDERS_URL)

        self.assertEqual(
            response.data["results"][0]["tickets"],
            [
                {
                    "id": ticket.id,
                    "row": 2,
                    "seat": 4,
                    "flight": {
                        "id": self.flight.id,
                        "source": "Chopin",
                        "destination": "El Prat",
                        "airplane": "SP-LRA",
                        "departure_time": "2030-06-01T10:00:00Z",
                        "arrival_time": "2030-06-01T13:00:00Z",
                    },
                }
            ],
        )

    def test_order_cannot_be_changed(self) -> None:
        order = sample_ticket(self.flight, self.user).order

        for method in (self.client.put, self.client.patch):
            response = method(
                order_url(order), self.payload((2, 2)), format="json"
            )
            self.assertEqual(
                response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED
            )

    def test_cancelled_order_frees_the_seat(self) -> None:
        order = sample_ticket(self.flight, self.user, row=3, seat=3).order

        response = self.client.delete(order_url(order))

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Ticket.objects.exists())
        self.client.force_authenticate(self.other_user)
        bought = self.client.post(
            ORDERS_URL, self.payload((3, 3)), format="json"
        )
        self.assertEqual(bought.status_code, status.HTTP_201_CREATED)

    def test_order_with_departed_flight_cannot_be_cancelled(self) -> None:
        order = sample_ticket(self.flight, self.user).order
        departed_flight = sample_flight(
            self.flight.route,
            departure_time=timezone.now() - timedelta(minutes=1),
        )
        order.tickets.create(flight=departed_flight, row=1, seat=1)

        response = self.client.delete(order_url(order))

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(order.tickets.count(), 2)

    def test_other_users_order_cannot_be_cancelled(self) -> None:
        order = sample_ticket(self.flight, self.other_user).order

        response = self.client.delete(order_url(order))

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertTrue(Order.objects.filter(id=order.id).exists())

    def test_number_of_queries_does_not_grow(self) -> None:
        for number in range(5):
            flight = sample_flight(
                sample_route(sample_airport(f"Airport {number}")),
                sample_airplane(),
            )
            sample_ticket(flight, self.user)

        with self.assertNumQueries(8):
            self.client.get(ORDERS_URL)
