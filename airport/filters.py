import django_filters
from django.db.models import Q, QuerySet
from django.utils import timezone

from airport.models import Airplane, AirplaneType, Airport, Flight, Route


def filter_by_airport(queryset: QuerySet, airport: str, text: str) -> QuerySet:
    """Find the text in the name of the airport or of its city."""
    return queryset.filter(
        Q(**{f"{airport}__name__icontains": text})
        | Q(**{f"{airport}__closest_big_city__name__icontains": text})
    )


class AirportFilter(django_filters.FilterSet):
    city = django_filters.CharFilter(
        field_name="closest_big_city__name",
        lookup_expr="icontains",
        label="Name of the city",
    )
    country = django_filters.CharFilter(
        field_name="closest_big_city__country__name",
        lookup_expr="icontains",
        label="Name of the country",
    )

    class Meta:
        model = Airport
        fields = ("city", "country")


class RouteFilter(django_filters.FilterSet):
    source = django_filters.CharFilter(
        method="filter_source", label="Source airport or city"
    )
    destination = django_filters.CharFilter(
        method="filter_destination", label="Destination airport or city"
    )

    class Meta:
        model = Route
        fields = ("source", "destination")

    def filter_source(
        self, queryset: QuerySet, name: str, value: str
    ) -> QuerySet:
        return filter_by_airport(queryset, "source", value)

    def filter_destination(
        self, queryset: QuerySet, name: str, value: str
    ) -> QuerySet:
        return filter_by_airport(queryset, "destination", value)


class AirplaneFilter(django_filters.FilterSet):
    airplane_type = django_filters.ModelChoiceFilter(
        queryset=AirplaneType.objects.all(), label="Id of the airplane type"
    )

    class Meta:
        model = Airplane
        fields = ("airplane_type",)


class FlightFilter(django_filters.FilterSet):
    source = django_filters.CharFilter(
        method="filter_source", label="Source airport or city"
    )
    destination = django_filters.CharFilter(
        method="filter_destination", label="Destination airport or city"
    )
    date = django_filters.DateFilter(
        field_name="departure_time",
        lookup_expr="date",
        label="Departure date (YYYY-MM-DD)",
    )
    available = django_filters.BooleanFilter(
        method="filter_available", label="Only flights that can be booked"
    )

    class Meta:
        model = Flight
        fields = ("source", "destination", "date", "available")

    def filter_source(
        self, queryset: QuerySet, name: str, value: str
    ) -> QuerySet:
        return filter_by_airport(queryset, "route__source", value)

    def filter_destination(
        self, queryset: QuerySet, name: str, value: str
    ) -> QuerySet:
        return filter_by_airport(queryset, "route__destination", value)

    def filter_available(
        self, queryset: QuerySet, name: str, value: bool
    ) -> QuerySet:
        if not value:
            return queryset

        return queryset.filter(
            tickets_available__gt=0, departure_time__gt=timezone.now()
        )
