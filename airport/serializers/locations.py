from rest_framework import serializers

from airport.models import Airport, City, Country


class CountrySerializer(serializers.ModelSerializer):
    class Meta:
        model = Country
        fields = ("id", "name")


class CitySerializer(serializers.ModelSerializer):
    class Meta:
        model = City
        fields = ("id", "name", "country")


class CityReadSerializer(CitySerializer):
    country = serializers.CharField(source="country.name", read_only=True)


class AirportSerializer(serializers.ModelSerializer):
    class Meta:
        model = Airport
        fields = ("id", "name", "closest_big_city")


class AirportReadSerializer(serializers.ModelSerializer):
    closest_big_city = serializers.CharField(
        source="closest_big_city.name", read_only=True
    )
    country = serializers.CharField(
        source="closest_big_city.country.name", read_only=True
    )

    class Meta:
        model = Airport
        fields = ("id", "name", "closest_big_city", "country")
