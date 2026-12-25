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

    def check_instance(self, instance: Flight, attrs: dict) -> None:
        super().check_instance(instance, attrs)
        crew = attrs.get("crew")
        if crew is None and self.instance:
            crew = self.instance.crew.all()

        instance.validate_crew(crew or [])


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
