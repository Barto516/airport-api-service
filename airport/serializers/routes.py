from rest_framework import serializers

from airport.models import Route
from airport.serializers.locations import AirportReadSerializer


class RouteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Route
        fields = ("id", "source", "destination", "distance")

    def validate(self, attrs: dict) -> dict:
        source = attrs.get("source", getattr(self.instance, "source", None))
        destination = attrs.get(
            "destination", getattr(self.instance, "destination", None)
        )
        if source == destination:
            raise serializers.ValidationError(
                {"destination": "Choose an airport other than the source."}
            )

        return attrs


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
