"""Service schedules — weekly templates that spawn concrete trips (05 doc).

Trip materialisation lives in docs/backend/07 (trips/dispatch); this app
owns the template + dated exceptions only.
"""

from django.core.exceptions import ValidationError
from django.db import models

from core.models import PublicIdMixin, TenantScopedModel


class ServiceSchedule(TenantScopedModel, PublicIdMixin):
    """e.g. "Weekdays 07:30, Marina → Ikorodu" — the template trips are
    generated from."""

    PUBLIC_REF_PREFIX = "sch_"

    route = models.ForeignKey("routes.Route", on_delete=models.PROTECT, related_name="schedules")
    departure_time = models.TimeField(help_text="Local time in the operator's configured timezone.")
    # [0..6], 0=Monday — JSON keeps us backend-portable (no ArrayField)
    days_of_week = models.JSONField(default=list)
    effective_from = models.DateField()
    effective_until = models.DateField(null=True, blank=True)
    sales_cutoff_minutes = models.PositiveIntegerField(
        default=30, help_text="Sales close N minutes before departure."
    )
    capacity_override = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="If set, overrides vessel capacity when trips are spawned.",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["route", "departure_time"]

    def clean(self):
        if self.days_of_week:
            days = self.days_of_week
            if (
                not isinstance(days, list)
                or not days
                or any(not isinstance(d, int) or d < 0 or d > 6 for d in days)
            ):
                raise ValidationError({"days_of_week": "Non-empty list of ints 0-6 (0=Monday)."})

    def __str__(self) -> str:
        return f"{self.route} @ {self.departure_time}"


class ScheduleException(TenantScopedModel):
    """A dated cancellation (or override) on a service schedule — holidays,
    weather holds, maintenance days."""

    schedule = models.ForeignKey(
        ServiceSchedule, on_delete=models.CASCADE, related_name="exceptions"
    )
    date = models.DateField()
    reason = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["date"]
        constraints = [
            models.UniqueConstraint(
                fields=["schedule", "date"], name="uniq_schedule_exception_date"
            )
        ]
