from collections.abc import Iterable
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from django.conf import settings
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateTimeRangeField, RangeOperators
from django.core.exceptions import ValidationError
from django.core.validators import (
    FileExtensionValidator,
    MaxValueValidator,
    MinValueValidator,
)
from django.db import models
from django.db.models import F, Func, Q
from django.utils.text import slugify


class Country(models.Model):
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        ordering = ("name",)
        verbose_name_plural = "countries"

    def __str__(self) -> str:
        return self.name


class City(models.Model):
    name = models.CharField(max_length=100)
    country = models.ForeignKey(
        Country, on_delete=models.PROTECT, related_name="cities"
    )

    class Meta:
        ordering = ("name",)
        verbose_name_plural = "cities"
        constraints = [
            models.UniqueConstraint(
                fields=("name", "country"), name="unique_city_in_country"
            )
        ]

    def __str__(self) -> str:
        return f"{self.name}, {self.country.name}"


class Airport(models.Model):
    name = models.CharField(max_length=255)
    closest_big_city = models.ForeignKey(
        City, on_delete=models.PROTECT, related_name="airports"
    )

    class Meta:
        ordering = ("name",)
        constraints = [
            models.UniqueConstraint(
                fields=("name", "closest_big_city"),
                name="unique_airport_in_city",
            )
        ]

    def __str__(self) -> str:
        return self.name


class Route(models.Model):
    source = models.ForeignKey(
        Airport, on_delete=models.PROTECT, related_name="departure_routes"
    )
    destination = models.ForeignKey(
        Airport, on_delete=models.PROTECT, related_name="arrival_routes"
    )
    distance = models.PositiveIntegerField(
        validators=[MinValueValidator(1)], help_text="Distance in kilometers"
    )

    class Meta:
        ordering = ("source__name", "destination__name")
        constraints = [
            models.UniqueConstraint(
                fields=("source", "destination"), name="unique_route"
            ),
            models.CheckConstraint(
                condition=~Q(source=F("destination")),
                name="route_between_different_airports",
                violation_error_message=(
                    "Source and destination must be different airports."
                ),
            ),
            models.CheckConstraint(
                condition=Q(distance__gte=1), name="route_distance_positive"
            ),
        ]

    def clean(self) -> None:
        if self.source_id and self.source_id == self.destination_id:
            raise ValidationError(
                {"destination": "Choose an airport other than the source."}
            )

    def __str__(self) -> str:
        return f"{self.source.name} - {self.destination.name}"


class AirplaneType(models.Model):
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        ordering = ("name",)

    def __str__(self) -> str:
        return self.name


def airplane_image_path(airplane: "Airplane", filename: str) -> str:
    extension = Path(filename).suffix.lower()
    return f"uploads/airplanes/{slugify(airplane.name)}-{uuid4()}{extension}"


class Airplane(models.Model):
    MAX_ROWS = 200
    MAX_SEATS_IN_ROW = 20

    name = models.CharField(max_length=255)
    rows = models.PositiveIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(MAX_ROWS)]
    )
    seats_in_row = models.PositiveIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(MAX_SEATS_IN_ROW)]
    )
    airplane_type = models.ForeignKey(
        AirplaneType, on_delete=models.PROTECT, related_name="airplanes"
    )
    image = models.ImageField(
        upload_to=airplane_image_path,
        blank=True,
        validators=[FileExtensionValidator(("jpg", "jpeg", "png", "webp"))],
    )

    class Meta:
        ordering = ("name",)
        constraints = [
            models.CheckConstraint(
                condition=Q(rows__gte=1, seats_in_row__gte=1),
                name="airplane_has_seats",
            )
        ]

    @property
    def capacity(self) -> int:
        return self.rows * self.seats_in_row

    def clean(self) -> None:
        if self.pk and self.rows and self.seats_in_row:
            sold_tickets = Ticket.objects.filter(flight__airplane=self)
            if sold_tickets.without_seat_in(self).exists():
                raise ValidationError(
                    "Some tickets are already sold for the removed seats."
                )

    def __str__(self) -> str:
        return self.name


class Crew(models.Model):
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)

    class Meta:
        ordering = ("last_name", "first_name")
        verbose_name = "crew member"

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"

    def __str__(self) -> str:
        return self.full_name


class FlightQuerySet(models.QuerySet):
    def overlapping(
        self, departure_time: datetime, arrival_time: datetime
    ) -> "FlightQuerySet":
        return self.filter(
            departure_time__lt=arrival_time, arrival_time__gt=departure_time
        )


class Flight(models.Model):
    route = models.ForeignKey(
        Route, on_delete=models.PROTECT, related_name="flights"
    )
    airplane = models.ForeignKey(
        Airplane, on_delete=models.PROTECT, related_name="flights"
    )
    departure_time = models.DateTimeField()
    arrival_time = models.DateTimeField()
    crew = models.ManyToManyField(Crew, related_name="flights", blank=True)

    objects = FlightQuerySet.as_manager()

    class Meta:
        ordering = ("departure_time",)
        constraints = [
            models.CheckConstraint(
                condition=Q(arrival_time__gt=F("departure_time")),
                name="flight_arrives_after_departure",
                violation_error_message=(
                    "Arrival time must be later than departure time."
                ),
            ),
            ExclusionConstraint(
                name="airplane_on_one_flight_at_a_time",
                expressions=[
                    ("airplane", RangeOperators.EQUAL),
                    (
                        Func(
                            "departure_time",
                            "arrival_time",
                            function="TSTZRANGE",
                            output_field=DateTimeRangeField(),
                        ),
                        RangeOperators.OVERLAPS,
                    ),
                ],
                violation_error_message=(
                    "This airplane is already on another flight at this time."
                ),
            ),
        ]

    def clean(self) -> None:
        if self.departure_time and self.arrival_time:
            if self.arrival_time <= self.departure_time:
                raise ValidationError(
                    {"arrival_time": "Arrival must be later than departure."}
                )

        if self.pk and self.airplane_id:
            if self.tickets.without_seat_in(self.airplane).exists():
                raise ValidationError(
                    {"airplane": "It is too small for the sold tickets."}
                )

    def validate_crew(self, crew: Iterable[Crew]) -> None:
        """Check that nobody from the crew is on another flight then."""
        other_flights = Flight.objects.overlapping(
            self.departure_time, self.arrival_time
        ).exclude(pk=self.pk)
        busy_crew = Crew.objects.filter(
            pk__in=[member.pk for member in crew], flights__in=other_flights
        ).distinct()

        if busy_crew:
            names = ", ".join(member.full_name for member in busy_crew)
            raise ValidationError(
                {"crew": f"Already on another flight at this time: {names}."}
            )

    def __str__(self) -> str:
        return f"{self.route} ({self.departure_time:%Y-%m-%d %H:%M})"


class Order(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="orders",
    )

    class Meta:
        ordering = ("-created_at",)

    def __str__(self) -> str:
        return f"Order #{self.pk}"


class TicketQuerySet(models.QuerySet):
    def without_seat_in(self, airplane: Airplane) -> "TicketQuerySet":
        return self.filter(
            Q(row__gt=airplane.rows) | Q(seat__gt=airplane.seats_in_row)
        )


class Ticket(models.Model):
    row = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    seat = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    flight = models.ForeignKey(
        Flight, on_delete=models.PROTECT, related_name="tickets"
    )
    order = models.ForeignKey(
        Order, on_delete=models.CASCADE, related_name="tickets"
    )

    objects = TicketQuerySet.as_manager()

    class Meta:
        ordering = ("row", "seat")
        constraints = [
            models.UniqueConstraint(
                fields=("flight", "row", "seat"),
                name="unique_seat_on_flight",
                violation_error_message="This seat is already taken.",
            ),
            models.CheckConstraint(
                condition=Q(row__gte=1, seat__gte=1),
                name="ticket_seat_positive",
            ),
        ]

    def clean(self) -> None:
        if not self.flight_id or self.row is None or self.seat is None:
            return

        airplane = self.flight.airplane
        errors = {}
        for field, value, limit in (
            ("row", self.row, airplane.rows),
            ("seat", self.seat, airplane.seats_in_row),
        ):
            if not 1 <= value <= limit:
                errors[field] = f"The {field} must be between 1 and {limit}."

        if errors:
            raise ValidationError(errors)

    def __str__(self) -> str:
        return f"Row {self.row}, seat {self.seat}"
