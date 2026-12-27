from django.contrib import admin

from .models import Booking, PassengerRecord, Ticket


class PassengerInline(admin.TabularInline):
    model = PassengerRecord
    extra = 0


class TicketInline(admin.TabularInline):
    model = Ticket
    extra = 0
    readonly_fields = ("public_ref", "qr_payload", "status")


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = (
        "public_ref",
        "operator",
        "trip",
        "channel",
        "status",
        "total_minor",
        "currency",
    )
    list_filter = ("status", "channel")
    search_fields = ("public_ref", "contact_name", "contact_phone")
    readonly_fields = ("public_ref",)
    inlines = [PassengerInline, TicketInline]


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ("public_ref", "operator", "trip", "status", "fare_minor")
    list_filter = ("status",)
    search_fields = ("public_ref",)
    readonly_fields = ("public_ref", "qr_payload")
