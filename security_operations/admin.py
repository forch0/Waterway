from django.contrib import admin

from .models import OverdueAlert, TripCheckIn


@admin.register(TripCheckIn)
class TripCheckInAdmin(admin.ModelAdmin):
    list_display = ("public_ref", "trip", "kind", "method", "occurred_at")
    list_filter = ("kind", "method")
    search_fields = ("public_ref", "reported_phone")
    readonly_fields = ("created_at", "updated_at")


@admin.register(OverdueAlert)
class OverdueAlertAdmin(admin.ModelAdmin):
    list_display = ("public_ref", "trip", "status", "resolution", "created_at")
    list_filter = ("status", "resolution")
    readonly_fields = ("created_at", "updated_at")
