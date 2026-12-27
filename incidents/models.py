"""Incident reports + route notices (13 doc).

- ``Incident`` — restricted security/operations reporting. Status
  distinguishes an *unverified report* from a *verified incident* —
  the platform never presents an unverified claim as fact (PRD §7.10,
  §11.3). Reads are owner/dispatcher only; any member can report.
- ``RouteNotice`` — customer-facing operational notices ("jetty closed",
  "delays expected") that expire automatically — stale safety claims are
  a liability, so expiry is required, not optional.
"""

from django.db import models
from django.utils import timezone

from core.models import PublicIdMixin, TenantScopedModel


class Incident(TenantScopedModel, PublicIdMixin):
    PUBLIC_REF_PREFIX = "inc_"

    class Status(models.TextChoices):
        REPORTED = "reported", "Reported — unverified"
        VERIFIED = "verified", "Verified"
        RESOLVED = "resolved", "Resolved"
        DISMISSED = "dismissed", "Dismissed"

    class Severity(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"
        CRITICAL = "critical", "Critical"

    trip = models.ForeignKey(
        "trips.Trip",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="incidents",
    )
    # kind=incident_category row in core.ReferenceData (FR-16)
    category = models.CharField(max_length=64)
    severity = models.CharField(max_length=16, choices=Severity.choices)
    title = models.CharField(max_length=255)
    description = models.TextField()
    occurred_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.REPORTED)
    reported_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        related_name="reported_incidents",
    )
    verified_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="verified_incidents",
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resolved_incidents",
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolution_notes = models.TextField(blank=True)
    # Sensitive by default — restricted roles only (PRD §11.3). Security
    # incidents may name suspects/victims; flag stays for future cases
    # where a category is deemed safe to share wider.
    restricted = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["operator", "status", "severity"])]

    def __str__(self) -> str:
        return f"{self.severity} {self.title}"


class RouteNotice(TenantScopedModel, PublicIdMixin):
    """Public-facing notice on a route/terminal — expires automatically."""

    PUBLIC_REF_PREFIX = "ntc_"

    class Severity(models.TextChoices):
        INFO = "info", "Info"
        WARNING = "warning", "Warning"
        CRITICAL = "critical", "Critical"

    route = models.ForeignKey(
        "routes.Route",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="notices",
        help_text="Null = operator-wide notice.",
    )
    terminal = models.ForeignKey(
        "terminals.Terminal",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="notices",
    )
    title = models.CharField(max_length=255)
    body = models.TextField()
    severity = models.CharField(max_length=16, choices=Severity.choices, default=Severity.INFO)
    is_published = models.BooleanField(default=False)
    # Required — a notice that can't expire becomes stale safety info.
    expires_at = models.DateTimeField()

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["operator", "is_published", "expires_at"])]

    @property
    def is_expired(self) -> bool:
        return timezone.now() >= self.expires_at

    def __str__(self) -> str:
        return self.title
