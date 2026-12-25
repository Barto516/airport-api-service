from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import serializers

from airport.models import Flight, Order, Ticket
from airport.serializers.base import ModelCleanSerializer

MAX_TICKETS_IN_ORDER = 20


class TicketSerializer(ModelCleanSerializer):
    class Meta:
        model = Ticket
        fields = ("id", "row", "seat", "flight")

    def validate_flight(self, flight: Flight) -> Flight:
        if flight.departure_time <= timezone.now():
            raise serializers.ValidationError("This flight has departed.")

        return flight


class OrderSerializer(serializers.ModelSerializer):
    tickets = TicketSerializer(
        many=True, allow_empty=False, max_length=MAX_TICKETS_IN_ORDER
    )

    class Meta:
        model = Order
        fields = ("id", "created_at", "tickets")

    def validate_tickets(self, tickets: list[dict]) -> list[dict]:
        seats = {
            (ticket["flight"].id, ticket["row"], ticket["seat"])
            for ticket in tickets
        }
        if len(seats) != len(tickets):
            raise serializers.ValidationError(
                "Each seat can be ordered only once."
            )

        return tickets

    def create(self, validated_data: dict) -> Order:
        tickets = validated_data.pop("tickets")

        try:
            with transaction.atomic():
                order = Order.objects.create(**validated_data)
                Ticket.objects.bulk_create(
                    Ticket(order=order, **ticket) for ticket in tickets
                )
        except IntegrityError:
            raise serializers.ValidationError(
                {"tickets": ["One of these seats has just been taken."]}
            )

        return order


class TicketFlightSerializer(serializers.ModelSerializer):
    source = serializers.CharField(source="route.source.name", read_only=True)
    destination = serializers.CharField(
        source="route.destination.name", read_only=True
    )
    airplane = serializers.CharField(source="airplane.name", read_only=True)

    class Meta:
        model = Flight
        fields = (
            "id",
            "source",
            "destination",
            "airplane",
            "departure_time",
            "arrival_time",
        )


class TicketReadSerializer(serializers.ModelSerializer):
    flight = TicketFlightSerializer(read_only=True)

    class Meta:
        model = Ticket
        fields = ("id", "row", "seat", "flight")


class OrderReadSerializer(serializers.ModelSerializer):
    tickets = TicketReadSerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = ("id", "created_at", "tickets")
