from django.db.models import ProtectedError, QuerySet
from rest_framework import serializers, status, viewsets
from rest_framework.request import Request
from rest_framework.response import Response

from airport.permissions import IsAdminOrIfAuthenticatedReadOnly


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

    def destroy(self, request: Request, *args, **kwargs) -> Response:
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response(
                {"detail": "This object is in use and cannot be deleted."},
                status=status.HTTP_409_CONFLICT,
            )
