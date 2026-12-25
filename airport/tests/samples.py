from datetime import datetime, timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AbstractUser
from django.utils import timezone

from airport.models import (
    Airplane,
    AirplaneType,
    Airport,
    City,
    Country,
    Crew,
    Flight,
    Order,
    Route,
    Ticket,
)

DEPARTURE = timezone.make_aware(datetime(2030, 6, 1, 10, 0))


def sample_user(email: str = "user@airport.com", **params) -> AbstractUser:
    return get_user_model().objects.create_user(email, "test-pass", **params)


def sample_city(name: str = "Warsaw", country: str = "Poland") -> City:
    return City.objects.get_or_create(
        name=name, country=Country.objects.get_or_create(name=country)[0]
    )[0]


def sample_airport(
    name: str = "Chopin", city: str = "Warsaw", country: str = "Poland"
) -> Airport:
    return Airport.objects.get_or_create(
        name=name, closest_big_city=sample_city(city, country)
    )[0]


def sample_route(
    source: Airport | None = None,
    destination: Airport | None = None,
    distance: int = 1870,
) -> Route:
    return Route.objects.create(
        source=source or sample_airport(),
        destination=destination
        or sample_airport("El Prat", "Barcelona", "Spain"),
        distance=distance,
    )


def sample_airplane(
    name: str = "SP-LRA", rows: int = 10, seats_in_row: int = 6
) -> Airplane:
    airplane_type, _ = AirplaneType.objects.get_or_create(name="Boeing 787")
    return Airplane.objects.create(
        name=name,
        rows=rows,
        seats_in_row=seats_in_row,
        airplane_type=airplane_type,
    )


def sample_crew(
    first_name: str = "Amelia", last_name: str = "Earhart"
) -> Crew:
    return Crew.objects.create(first_name=first_name, last_name=last_name)


def sample_flight(
    route: Route | None = None,
    airplane: Airplane | None = None,
    departure_time: datetime = DEPARTURE,
    hours: int = 3,
) -> Flight:
    return Flight.objects.create(
        route=route or sample_route(),
        airplane=airplane or sample_airplane(),
        departure_time=departure_time,
        arrival_time=departure_time + timedelta(hours=hours),
    )


def sample_ticket(
    flight: Flight, user: AbstractUser, row: int = 1, seat: int = 1
) -> Ticket:
    return Ticket.objects.create(
        flight=flight,
        order=Order.objects.create(user=user),
        row=row,
        seat=seat,
    )
