from rest_framework import serializers

from airport.models import Flight, Ticket
from airport.serializers.airplanes import AirplaneReadSerializer
from airport.serializers.base import ModelCleanSerializer
from airport.serializers.crew import CrewSerializer
from airport.serializers.routes import RouteDetailSerializer


class FlightSerializer(ModelCleanSerializer):
    class Meta:
        model = Flight
        fields = (
            "id",
            "route",
            "airplane",
            "departure_time",
            "arrival_time",
            "crew",
        )

    def validate(self, attrs: dict) -> dict:
        attrs = super().validate(attrs)
        departure_time = attrs.get(
            "departure_time", getattr(self.instance, "departure_time", None)
        )
        arrival_time = attrs.get(
            "arrival_time", getattr(self.instance, "arrival_time", None)
        )
        if arrival_time <= departure_time:
            raise serializers.ValidationError(
                {"arrival_time": "Arrival must be later than departure."}
            )

        return attrs


class FlightListSerializer(serializers.ModelSerializer):
    source = serializers.CharField(source="route.source.name", read_only=True)
    source_city = serializers.CharField(
        source="route.source.closest_big_city.name", read_only=True
    )
    destination = serializers.CharField(
        source="route.destination.name", read_only=True
    )
    destination_city = serializers.CharField(
        source="route.destination.closest_big_city.name", read_only=True
    )
    airplane = serializers.CharField(source="airplane.name", read_only=True)
    tickets_available = serializers.IntegerField(read_only=True)

    class Meta:
        model = Flight
        fields = (
            "id",
            "source",
            "source_city",
            "destination",
            "destination_city",
            "airplane",
            "departure_time",
            "arrival_time",
            "tickets_available",
        )


class TakenSeatSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ticket
        fields = ("row", "seat")


class FlightDetailSerializer(serializers.ModelSerializer):
    route = RouteDetailSerializer(read_only=True)
    airplane = AirplaneReadSerializer(read_only=True)
    crew = CrewSerializer(many=True, read_only=True)
    tickets_available = serializers.IntegerField(read_only=True)
    taken_seats = TakenSeatSerializer(
        source="tickets", many=True, read_only=True
    )

    class Meta:
        model = Flight
        fields = (
            "id",
            "route",
            "airplane",
            "departure_time",
            "arrival_time",
            "crew",
            "tickets_available",
            "taken_seats",
        )
