from django.urls import include, path
from rest_framework import routers

from airport.views.airplanes import AirplaneTypeViewSet, AirplaneViewSet
from airport.views.crew import CrewViewSet
from airport.views.flights import FlightViewSet
from airport.views.locations import (
    AirportViewSet,
    CityViewSet,
    CountryViewSet,
)
from airport.views.orders import OrderViewSet
from airport.views.routes import RouteViewSet

router = routers.DefaultRouter()
router.register("countries", CountryViewSet)
router.register("cities", CityViewSet)
router.register("airports", AirportViewSet)
router.register("routes", RouteViewSet)
router.register("airplane-types", AirplaneTypeViewSet)
router.register("airplanes", AirplaneViewSet)
router.register("crew", CrewViewSet)
router.register("flights", FlightViewSet)
router.register("orders", OrderViewSet)

urlpatterns = [path("", include(router.urls))]

app_name = "airport"
