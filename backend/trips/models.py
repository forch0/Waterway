"""Trip — the dispatchable journey at the heart of the platform (07 doc).

State machine (PRD §7.5):
    scheduled → boarding → ready → departed → arrived → closed
    scheduled|boarding|ready → cancelled

``window`` is a denormalised tstzrange of [departure_at, arrival_est] that
backs a Postgres exclusion constraint: one vessel, no overlapping live
trips — the DB itself rejects double-booking under concurrency.
"""

from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateTimeRangeField, RangeOperators
from django.db import models

from core.models import PublicIdMixin, TenantScopedModel

# States that occupy a vessel / gate booking — module-level so Meta can
# reference it in the exclusion constraint.
LIVE_TRIP_STATUSES = ("scheduled", "boarding", "ready", "departed")


class Trip(TenantScopedModel, PublicIdMixin):
    PUBLIC_REF_PREFIX = "trp_"

    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Scheduled"
        BOARDING = "boarding", "Boarding"
        READY = "ready", "Ready to depart"
        DEPARTED = "departed", "Departed"
        ARRIVED = "arrived", "Arrived"
        CLOSED = "closed", "Closed out"
        CANCELLED = "cancelled", "Cancelled"

    TRANSITIONS: dict[str, set[str]] = {
        Status.SCHEDULED: {Status.BOARDING, Status.CANCELLED},
        Status.BOARDING: {Status.READY, Status.CANCELLED},
        Status.READY: {Status.DEPARTED, Status.CANCELLED},
        Status.DEPARTED: {Status.ARRIVED},
        Status.ARRIVED: {Status.CLOSED},
        Status.CLOSED: set(),
        Status.CANCELLED: set(),
    }

    schedule = models.ForeignKey(
        "schedules.ServiceSchedule",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="trips",
        help_text="The template this trip was generated from, if any.",
    )
    route = models.ForeignKey("routes.Route", on_delete=models.PROTECT, related_name="trips")
    vessel = models.ForeignKey("vessels.Vessel", on_delete=models.PROTECT, related_name="trips")
    departure_at = models.DateTimeField()
    arrival_est = models.DateTimeField(
        help_text="Estimated arrival — drives overdue detection (12)."
    )
    window = DateTimeRangeField(
        null=True,
        editable=False,
        help_text="Denormalised [departure_at, arrival_est] for the "
        "vessel-overlap exclusion constraint.",
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.SCHEDULED)
    capacity = models.PositiveIntegerField(
        help_text="Snapshot of sellable seats — never exceeds vessel cap."
    )
    sold_count = models.PositiveIntegerField(
        default=0,
        help_text="Seats sold/held — incremented under row lock; the "
        "check constraint below is the concurrency backstop (FR-06).",
    )
    sales_cutoff_minutes = models.PositiveIntegerField(default=30)
    cancel_reason = models.CharField(max_length=255, blank=True)
    departed_at = models.DateTimeField(null=True, blank=True)
    arrived_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["departure_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(sold_count__lte=models.F("capacity")),
                name="trip_sold_within_capacity",
            ),
            ExclusionConstraint(
                name="trip_vessel_no_overlap",
                expressions=[
                    ("vessel", RangeOperators.EQUAL),
                    ("window", RangeOperators.OVERLAPS),
                ],
                condition=models.Q(status__in=LIVE_TRIP_STATUSES),
            ),
        ]

    def save(self, *args, **kwargs):
        if self.departure_at and self.arrival_est:
            self.window = (self.departure_at, self.arrival_est)
        super().save(*args, **kwargs)

    def readiness_errors(self) -> list[str]:
        """Why this trip can't go to ``departed``. Implemented in
        services.readiness_errors — kept as a thin model façade."""
        from .services import readiness_errors

        return readiness_errors(self)

    def __str__(self) -> str:
        return f"{self.route} {self.departure_at:%Y-%m-%d %H:%M}"


def _new_sms_code() -> str:
    import secrets

    return secrets.token_hex(4).upper()  # 8 chars, keypad-friendly


class TripCrewAssignment(TenantScopedModel):
    """A crew member bound to a trip with their role snapshot.

    ``sms_code`` is the capability token for feature-phone check-ins —
    crew texts e.g. ``ARRIVED <code>`` (PRD §7.10)."""

    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name="crew_assignments")
    crew_member = models.ForeignKey(
        "crew.CrewMember",
        on_delete=models.CASCADE,
        related_name="trip_assignments",
    )
    sms_code = models.CharField(max_length=12, unique=True, editable=False, default=_new_sms_code)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["trip", "crew_member"], name="uniq_trip_crew")
        ]
