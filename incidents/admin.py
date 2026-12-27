from django.contrib import admin

from .models import Incident, RouteNotice


@admin.register(Incident)
class IncidentAdmin(admin.ModelAdmin):
    list_display = ("public_ref", "title", "severity", "status", "operator", "created_at")
    list_filter = ("status", "severity")
    search_fields = ("public_ref", "title")
    readonly_fields = ("created_at", "updated_at")


@admin.register(RouteNotice)
class RouteNoticeAdmin(admin.ModelAdmin):
    list_display = ("title", "operator", "severity", "is_published", "expires_at")
    list_filter = ("severity", "is_published")
    readonly_fields = ("created_at", "updated_at")
