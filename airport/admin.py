from django import forms
from django.contrib import admin

from airport.models import (
    Airplane,
    AirplaneType,
    Airport,
    City,
    Country,
    Crew,
    Flight,
    Order,
    Route,
    Ticket,
)


@admin.register(Country)
class CountryAdmin(admin.ModelAdmin):
    search_fields = ("name",)


@admin.register(City)
class CityAdmin(admin.ModelAdmin):
    list_display = ("name", "country")
    list_select_related = ("country",)
    search_fields = ("name", "country__name")
    autocomplete_fields = ("country",)


@admin.register(Airport)
class AirportAdmin(admin.ModelAdmin):
    list_display = ("name", "closest_big_city")
    list_select_related = ("closest_big_city__country",)
    search_fields = ("name", "closest_big_city__name")
    autocomplete_fields = ("closest_big_city",)


@admin.register(Route)
class RouteAdmin(admin.ModelAdmin):
    list_display = ("source", "destination", "distance")
    list_select_related = ("source", "destination")
    search_fields = ("source__name", "destination__name")
    autocomplete_fields = ("source", "destination")


@admin.register(AirplaneType)
class AirplaneTypeAdmin(admin.ModelAdmin):
    search_fields = ("name",)


@admin.register(Airplane)
class AirplaneAdmin(admin.ModelAdmin):
    list_display = ("name", "airplane_type", "capacity")
    list_select_related = ("airplane_type",)
    list_filter = ("airplane_type",)
    search_fields = ("name",)


@admin.register(Crew)
class CrewAdmin(admin.ModelAdmin):
    list_display = ("first_name", "last_name")
    search_fields = ("first_name", "last_name")


class FlightForm(forms.ModelForm):
    def clean(self) -> dict:
        data = super().clean()
        if all(
            data.get(field)
            for field in ("departure_time", "arrival_time", "crew")
        ):
            Flight(
                pk=self.instance.pk,
                departure_time=data["departure_time"],
                arrival_time=data["arrival_time"],
            ).validate_crew(data["crew"])

        return data


@admin.register(Flight)
class FlightAdmin(admin.ModelAdmin):
    form = FlightForm
    list_display = ("route", "airplane", "departure_time", "arrival_time")
    list_select_related = ("route__source", "route__destination", "airplane")
    list_filter = ("departure_time", "airplane")
    search_fields = (
        "route__source__name",
        "route__destination__name",
        "airplane__name",
    )
    autocomplete_fields = ("route", "airplane", "crew")


class TicketInline(admin.TabularInline):
    model = Ticket
    extra = 1
    autocomplete_fields = ("flight",)


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "created_at")
    list_select_related = ("user",)
    search_fields = ("user__email",)
    autocomplete_fields = ("user",)
    inlines = (TicketInline,)
