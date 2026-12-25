from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response

from airport.filters import AirplaneFilter
from airport.models import Airplane, AirplaneType
from airport.serializers.airplanes import (
    AirplaneImageSerializer,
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
        "upload_image": AirplaneImageSerializer,
    }
    filterset_class = AirplaneFilter

    @extend_schema(request={"multipart/form-data": AirplaneImageSerializer})
    @action(methods=["POST"], detail=True, url_path="upload-image")
    def upload_image(self, request: Request, pk: str) -> Response:
        """Add or replace the image of the airplane."""
        serializer = self.get_serializer(self.get_object(), data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)
