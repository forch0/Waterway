from django.contrib import admin

from .models import BoardingEvent, Manifest


@admin.register(BoardingEvent)
class BoardingEventAdmin(admin.ModelAdmin):
    list_display = ("public_ref", "ticket", "kind", "source", "occurred_at")
    list_filter = ("kind", "source")
    search_fields = ("public_ref", "ticket__public_ref")
    readonly_fields = ("created_at", "updated_at")


@admin.register(Manifest)
class ManifestAdmin(admin.ModelAdmin):
    list_display = ("public_ref", "trip", "version", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("public_ref",)
    readonly_fields = ("created_at", "updated_at", "checksum", "payload")
