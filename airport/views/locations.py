from airport.filters import AirportFilter
from airport.models import Airport, City, Country
from airport.serializers.locations import (
    AirportReadSerializer,
    AirportSerializer,
    CityReadSerializer,
    CitySerializer,
    CountrySerializer,
)
from airport.views.base import AdminManagedViewSet


class CountryViewSet(AdminManagedViewSet):
    queryset = Country.objects.all()
    serializer_class = CountrySerializer


class CityViewSet(AdminManagedViewSet):
    queryset = City.objects.select_related("country")
    serializer_class = CitySerializer
    action_serializers = {
        "list": CityReadSerializer,
        "retrieve": CityReadSerializer,
    }


class AirportViewSet(AdminManagedViewSet):
    queryset = Airport.objects.select_related("closest_big_city__country")
    serializer_class = AirportSerializer
    action_serializers = {
        "list": AirportReadSerializer,
        "retrieve": AirportReadSerializer,
    }
    filterset_class = AirportFilter
