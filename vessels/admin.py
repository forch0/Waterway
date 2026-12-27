from django.contrib import admin

from .models import Vessel, VesselDefect, VesselDocument


class DefectInline(admin.TabularInline):
    model = VesselDefect
    extra = 0


class DocumentInline(admin.TabularInline):
    model = VesselDocument
    extra = 0


@admin.register(Vessel)
class VesselAdmin(admin.ModelAdmin):
    list_display = ("name", "operator", "vessel_type", "capacity", "status")
    list_filter = ("status", "vessel_type")
    inlines = [DocumentInline, DefectInline]
