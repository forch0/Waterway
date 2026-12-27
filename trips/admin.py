from django.contrib import admin

from .models import Trip, TripCrewAssignment


class CrewAssignmentInline(admin.TabularInline):
    model = TripCrewAssignment
    extra = 0


@admin.register(Trip)
class TripAdmin(admin.ModelAdmin):
    list_display = ("route", "vessel", "operator", "departure_at", "status", "capacity")
    list_filter = ("status",)
    readonly_fields = ("departed_at", "arrived_at", "closed_at", "window")
    inlines = [CrewAssignmentInline]
