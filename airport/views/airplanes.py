from airport.models import Airplane, AirplaneType
from airport.serializers.airplanes import (
    AirplaneReadSerializer,
    AirplaneSerializer,
    AirplaneTypeSerializer,
)
from airport.views.base import AdminManagedViewSet


class AirplaneTypeViewSet(AdminManagedViewSet):
    queryset = AirplaneType.objects.all()
    serializer_class = AirplaneTypeSerializer


class AirplaneViewSet(AdminManagedViewSet):
    queryset = Airplane.objects.select_related("airplane_type")
    serializer_class = AirplaneSerializer
    action_serializers = {
        "list": AirplaneReadSerializer,
        "retrieve": AirplaneReadSerializer,
    }
