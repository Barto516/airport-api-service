from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from airport.models import Airplane, Airport, Crew, Flight, Route
from airport.tests.samples import sample_flight


class DemoDataTests(TestCase):
    def create_demo_data(self) -> str:
        output = StringIO()
        call_command("create_demo_data", stdout=output)
        return output.getvalue()

    def count_objects(self) -> list[int]:
        return [
            model.objects.count()
            for model in (Airport, Route, Airplane, Crew, Flight)
        ]

    def test_command_creates_future_flights(self) -> None:
        self.assertIn("new flights: 42", self.create_demo_data())

        self.assertEqual(self.count_objects(), [5, 6, 3, 6, 42])
        self.assertFalse(
            Flight.objects.filter(departure_time__lte=timezone.now()).exists()
        )
        for flight in Flight.objects.prefetch_related("crew"):
            flight.clean()
            flight.validate_crew(flight.crew.all())
            self.assertEqual(flight.crew.count(), 2)

    def test_command_can_be_used_again(self) -> None:
        self.create_demo_data()
        objects = self.count_objects()

        self.assertIn("new flights: 0", self.create_demo_data())

        self.assertEqual(self.count_objects(), objects)

    def test_command_skips_flights_of_busy_airplane(self) -> None:
        self.create_demo_data()
        first = Flight.objects.first()
        Flight.objects.exclude(pk=first.pk).delete()
        own_flight = sample_flight(airplane=first.airplane)
        Flight.objects.filter(pk=own_flight.pk).update(
            departure_time=first.departure_time + timedelta(days=1),
            arrival_time=first.arrival_time + timedelta(days=1),
        )

        self.assertIn("new flights: 40", self.create_demo_data())
