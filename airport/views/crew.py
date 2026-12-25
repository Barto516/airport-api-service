from airport.models import Crew
from airport.serializers.crew import CrewSerializer
from airport.views.base import AdminManagedViewSet


class CrewViewSet(AdminManagedViewSet):
    queryset = Crew.objects.all()
    serializer_class = CrewSerializer
