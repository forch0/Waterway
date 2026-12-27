"""Trip monitoring — check-ins and overdue alerts (12 doc).

- ``TripCheckIn`` — a crew-reported progress record. SMS check-ins are
  supported because crew phones may be feature phones: each
  ``TripCrewAssignment`` carries an unguessable ``sms_code``.
- ``OverdueAlert`` — raised only for DEPARTED trips past their
  ``arrival_est`` + grace. A trip stuck in boarding never fires a false
  "overdue" (PRD §7.10). Alerts are human-in-the-loop: staff acknowledge
  and resolve; nothing auto-dispatches.
"""

from django.db import models

from core.models import PublicIdMixin, TenantScopedModel


class TripCheckIn(TenantScopedModel, PublicIdMixin):
    PUBLIC_REF_PREFIX = "chk_"

    class Kind(models.TextChoices):
        POSITION = "position", "Position report"
        ARRIVED_SAFE = "arrived_safe", "Arrived safely"

    class Method(models.TextChoices):
        WEB = "web", "Web app"
        SMS = "sms", "SMS code"

    trip = models.ForeignKey("trips.Trip", on_delete=models.CASCADE, related_name="checkins")
    assignment = models.ForeignKey(
        "trips.TripCrewAssignment",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="checkins",
        help_text="Which crew member reported — known for SMS code check-ins.",
    )
    kind = models.CharField(max_length=16, choices=Kind.choices)
    method = models.CharField(max_length=8, choices=Method.choices, default=Method.WEB)
    reported_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="trip_checkins",
    )
    reported_phone = models.CharField(max_length=32, blank=True)
    note = models.CharField(max_length=255, blank=True)
    occurred_at = models.DateTimeField()

    class Meta:
        ordering = ["-occurred_at"]
        indexes = [models.Index(fields=["trip", "kind"])]

    def __str__(self) -> str:
        return f"{self.trip} {self.kind}"


class OverdueAlert(TenantScopedModel, PublicIdMixin):
    """A departed trip that hasn't arrived/checked in within the grace
    window. Human-in-the-loop — ack and resolution are manual (§7.10)."""

    PUBLIC_REF_PREFIX = "ova_"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        ACKNOWLEDGED = "acknowledged", "Acknowledged"
        RESOLVED = "resolved", "Resolved"

    class Resolution(models.TextChoices):
        ARRIVED = "arrived", "Trip confirmed arrived"
        CONTACT_MADE = "contact_made", "Crew contacted — safe"
        FALSE_ALARM = "false_alarm", "False alarm"

    trip = models.ForeignKey("trips.Trip", on_delete=models.CASCADE, related_name="overdue_alerts")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)
    acknowledged_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="acknowledged_alerts",
    )
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resolved_alerts",
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolution = models.CharField(max_length=16, choices=Resolution.choices, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["trip"],
                condition=models.Q(status__in=("open", "acknowledged")),
                name="uniq_open_alert_per_trip",
            )
        ]

    def __str__(self) -> str:
        return f"overdue {self.trip} ({self.status})"
