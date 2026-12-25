from django.db.models import Count, F, QuerySet

from airport.filters import FlightFilter
from airport.models import Flight
from airport.serializers.flights import (
    FlightDetailSerializer,
    FlightListSerializer,
    FlightSerializer,
)
from airport.views.base import AdminManagedViewSet


class FlightViewSet(AdminManagedViewSet):
    queryset = Flight.objects.all()
    serializer_class = FlightSerializer
    action_serializers = {
        "list": FlightListSerializer,
        "retrieve": FlightDetailSerializer,
    }
    filterset_class = FlightFilter

    def get_queryset(self) -> QuerySet[Flight]:
        queryset = super().get_queryset()

        if self.action in ("list", "retrieve"):
            queryset = queryset.select_related(
                "route__source__closest_big_city__country",
                "route__destination__closest_big_city__country",
                "airplane__airplane_type",
            ).annotate(
                tickets_available=(
                    F("airplane__rows") * F("airplane__seats_in_row")
                    - Count("tickets")
                )
            )

        return queryset
