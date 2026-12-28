from django.contrib import admin

from .models import ScheduleException, ServiceSchedule


class ExceptionInline(admin.TabularInline):
    model = ScheduleException
    extra = 0


@admin.register(ServiceSchedule)
class ServiceScheduleAdmin(admin.ModelAdmin):
    list_display = (
        "route",
        "operator",
        "departure_time",
        "days_of_week",
        "effective_from",
        "is_active",
    )
    list_filter = ("is_active",)
    inlines = [ExceptionInline]
