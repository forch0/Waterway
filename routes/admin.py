from django.contrib import admin

from .models import FareRule, Route, RouteStop


class RouteStopInline(admin.TabularInline):
    model = RouteStop
    extra = 0


@admin.register(Route)
class RouteAdmin(admin.ModelAdmin):
    list_display = ("name", "operator", "origin", "destination", "is_active")
    list_filter = ("is_active",)
    inlines = [RouteStopInline]


@admin.register(FareRule)
class FareRuleAdmin(admin.ModelAdmin):
    list_display = (
        "route",
        "passenger_category",
        "amount_minor",
        "currency",
        "effective_from",
        "effective_to",
        "is_active",
    )
    list_filter = ("passenger_category", "is_active")
