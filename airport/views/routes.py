from airport.filters import RouteFilter
from airport.models import Route
from airport.serializers.routes import (
    RouteDetailSerializer,
    RouteListSerializer,
    RouteSerializer,
)
from airport.views.base import AdminManagedViewSet


class RouteViewSet(AdminManagedViewSet):
    queryset = Route.objects.select_related(
        "source__closest_big_city__country",
        "destination__closest_big_city__country",
    )
    serializer_class = RouteSerializer
    action_serializers = {
        "list": RouteListSerializer,
        "retrieve": RouteDetailSerializer,
    }
    filterset_class = RouteFilter
