from rest_framework import serializers

from airport.models import Route
from airport.serializers.base import ModelCleanSerializer
from airport.serializers.locations import AirportReadSerializer


class RouteSerializer(ModelCleanSerializer):
    class Meta:
        model = Route
        fields = ("id", "source", "destination", "distance")


class RouteListSerializer(serializers.ModelSerializer):
    source = serializers.CharField(source="source.name", read_only=True)
    source_city = serializers.CharField(
        source="source.closest_big_city.name", read_only=True
    )
    destination = serializers.CharField(
        source="destination.name", read_only=True
    )
    destination_city = serializers.CharField(
        source="destination.closest_big_city.name", read_only=True
    )

    class Meta:
        model = Route
        fields = (
            "id",
            "source",
            "source_city",
            "destination",
            "destination_city",
            "distance",
        )


class RouteDetailSerializer(serializers.ModelSerializer):
    source = AirportReadSerializer(read_only=True)
    destination = AirportReadSerializer(read_only=True)

    class Meta:
        model = Route
        fields = ("id", "source", "destination", "distance")
