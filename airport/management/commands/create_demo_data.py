from datetime import datetime, time, timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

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

DAYS = 7

# Airport, city, country
AIRPORTS = (
    ("Warsaw Chopin", "Warsaw", "Poland"),
    ("Krakow Balice", "Krakow", "Poland"),
    ("Oslo Gardermoen", "Oslo", "Norway"),
    ("Barcelona El Prat", "Barcelona", "Spain"),
    ("London Heathrow", "London", "United Kingdom"),
)

# Name, type, rows, seats in row, crew
AIRPLANES = (
    ("SP-LRA", "Boeing 787", 40, 9, ("Anna Nowak", "Piotr Zielinski")),
    ("SP-LVA", "Boeing 737", 31, 6, ("Marta Lis", "Jan Wilk")),
    ("SP-LIA", "Embraer 175", 20, 4, ("Ewa Sowa", "Adam Kruk")),
)

# Airplane, source, destination, distance in km, takeoff hour, duration
SCHEDULE = (
    ("SP-LRA", "Warsaw Chopin", "Barcelona El Prat", 1870, 7, 3),
    ("SP-LRA", "Barcelona El Prat", "Warsaw Chopin", 1870, 12, 3),
    ("SP-LVA", "Warsaw Chopin", "London Heathrow", 1470, 8, 3),
    ("SP-LVA", "London Heathrow", "Warsaw Chopin", 1470, 13, 3),
    ("SP-LIA", "Krakow Balice", "Oslo Gardermoen", 1370, 9, 2),
    ("SP-LIA", "Oslo Gardermoen", "Krakow Balice", 1370, 14, 2),
)


class Command(BaseCommand):
    help = "Create demo airports and flights for a week"  # noqa: VNE003

    @transaction.atomic
    def handle(self, *args, **options) -> None:
        airports = {
            name: self.get_airport(name, city, country)
            for name, city, country in AIRPORTS
        }
        airplanes = {}
        crews = {}
        for name, type_name, rows, seats_in_row, crew in AIRPLANES:
            airplanes[name] = self.get_airplane(
                name, type_name, rows, seats_in_row
            )
            crews[name] = [self.get_crew_member(member) for member in crew]

        created = 0
        for airplane, source, destination, distance, hour, hours in SCHEDULE:
            route, _ = Route.objects.get_or_create(
                source=airports[source],
                destination=airports[destination],
                defaults={"distance": distance},
            )
            for day in range(1, DAYS + 1):
                date = timezone.localdate() + timedelta(days=day)
                departure_time = timezone.make_aware(
                    datetime.combine(date, time(hour))
                )
                created += self.create_flight(
                    route,
                    airplanes[airplane],
                    crews[airplane],
                    departure_time,
                    departure_time + timedelta(hours=hours),
                )

        self.stdout.write(
            self.style.SUCCESS(f"Demo data is ready, new flights: {created}.")
        )

    @staticmethod
    def get_airport(name: str, city_name: str, country_name: str) -> Airport:
        country, _ = Country.objects.get_or_create(name=country_name)
        city, _ = City.objects.get_or_create(name=city_name, country=country)
        airport, _ = Airport.objects.get_or_create(
            name=name, closest_big_city=city
        )
        return airport

    @staticmethod
    def get_airplane(
        name: str, type_name: str, rows: int, seats_in_row: int
    ) -> Airplane:
        airplane_type, _ = AirplaneType.objects.get_or_create(name=type_name)
        return Airplane.objects.filter(
            name=name
        ).first() or Airplane.objects.create(
            name=name,
            airplane_type=airplane_type,
            rows=rows,
            seats_in_row=seats_in_row,
        )

    @staticmethod
    def get_crew_member(full_name: str) -> Crew:
        first_name, last_name = full_name.split()
        names = {"first_name": first_name, "last_name": last_name}
        return Crew.objects.filter(**names).first() or Crew.objects.create(
            **names
        )

    @staticmethod
    def create_flight(
        route: Route,
        airplane: Airplane,
        crew: list[Crew],
        departure_time: datetime,
        arrival_time: datetime,
    ) -> bool:
        """Create the flight unless its airplane or crew is already busy."""
        if (
            Flight.objects.overlapping(departure_time, arrival_time)
            .filter(Q(airplane=airplane) | Q(crew__in=crew))
            .exists()
        ):
            return False

        flight = Flight.objects.create(
            route=route,
            airplane=airplane,
            departure_time=departure_time,
            arrival_time=arrival_time,
        )
        flight.crew.set(crew)
        return True
