from django.db.models import QuerySet
from django.utils import timezone
from drf_spectacular.utils import (
    OpenApiResponse,
    extend_schema,
    extend_schema_view,
)
from rest_framework import mixins, serializers, viewsets

from airport.models import Order
from airport.serializers.orders import OrderReadSerializer, OrderSerializer
from core.exceptions import Conflict


@extend_schema_view(
    list=extend_schema(description="Your orders, the newest first."),
    retrieve=extend_schema(description="One of your orders."),
    create=extend_schema(
        description="Book up to 20 seats, also on different flights."
    ),
    destroy=extend_schema(
        description="Cancel your order. Its seats can be booked again.",
        responses={
            204: None,
            409: OpenApiResponse(description="A flight has departed."),
        },
    ),
)
class OrderViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """Every logged-in user can create, see and cancel only their orders."""

    queryset = Order.objects.prefetch_related(
        "tickets__flight__route__source",
        "tickets__flight__route__destination",
        "tickets__flight__airplane",
    )
    serializer_class = OrderSerializer

    def get_queryset(self) -> QuerySet[Order]:
        return super().get_queryset().filter(user=self.request.user)

    def get_serializer_class(self) -> type[serializers.BaseSerializer]:
        if self.action in ("list", "retrieve"):
            return OrderReadSerializer

        return OrderSerializer

    def perform_create(self, serializer: OrderSerializer) -> None:
        serializer.save(user=self.request.user)

    def perform_destroy(self, order: Order) -> None:
        if order.tickets.filter(
            flight__departure_time__lte=timezone.now()
        ).exists():
            raise Conflict(
                "An order with a departed flight cannot be cancelled."
            )

        order.delete()
