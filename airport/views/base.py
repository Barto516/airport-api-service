from django.db import IntegrityError
from django.db.models import ProtectedError, QuerySet
from drf_spectacular.utils import (
    OpenApiResponse,
    extend_schema,
    extend_schema_view,
)
from rest_framework import serializers, viewsets
from rest_framework.response import Response

from airport.permissions import IsAdminOrIfAuthenticatedReadOnly
from core.exceptions import Conflict


@extend_schema_view(
    destroy=extend_schema(
        responses={
            204: None,
            409: OpenApiResponse(description="The object is in use."),
        }
    )
)
class AdminManagedViewSet(viewsets.ModelViewSet):
    """Admins can change the data, other logged-in users can only read it."""

    permission_classes = (IsAdminOrIfAuthenticatedReadOnly,)
    action_serializers = {}

    def get_serializer_class(self) -> type[serializers.BaseSerializer]:
        return self.action_serializers.get(self.action, self.serializer_class)

    def filter_queryset(self, queryset: QuerySet) -> QuerySet:
        if self.action != "list":
            return queryset

        return super().filter_queryset(queryset)

    def handle_exception(self, exc: Exception) -> Response:
        if isinstance(exc, ProtectedError):
            exc = Conflict("This object is in use and cannot be deleted.")
        elif isinstance(exc, IntegrityError):
            exc = Conflict()

        return super().handle_exception(exc)
