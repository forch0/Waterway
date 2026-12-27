"""Fleet registry — vessels, compliance documents, defect log (06 doc).

Dispatchability rule consumed by trips (07): status=active AND no open
critical defect. Document verification mirrors the operator document
register (04).
"""

from django.db import models

from core.models import PublicIdMixin, TenantScopedModel


class Vessel(TenantScopedModel, PublicIdMixin):
    PUBLIC_REF_PREFIX = "vs_"

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        MAINTENANCE = "maintenance", "Maintenance"
        RETIRED = "retired", "Retired"

    name = models.CharField(max_length=255)
    registration_number = models.CharField(max_length=64, blank=True)
    # kind=vessel_type row in core.ReferenceData
    vessel_type = models.CharField(max_length=64, blank=True)
    capacity = models.PositiveIntegerField(
        help_text="Hard cap on passengers per trip — never overridden "
        "upward at booking time (FR-06)."
    )
    home_terminal = models.ForeignKey(
        "terminals.Terminal",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="home_vessels",
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)

    class Meta:
        ordering = ["name"]

    @property
    def is_dispatchable(self) -> bool:
        return (
            self.status == self.Status.ACTIVE
            and not self.defects.filter(
                status=VesselDefect.Status.OPEN,
                severity=VesselDefect.Severity.CRITICAL,
            ).exists()
        )

    def __str__(self) -> str:
        return self.name


class VesselDocument(TenantScopedModel):
    """Registration/inspection/insurance evidence per vessel."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending review"
        VERIFIED = "verified", "Verified"
        REJECTED = "rejected", "Rejected"

    vessel = models.ForeignKey(Vessel, on_delete=models.CASCADE, related_name="documents")
    document_type = models.CharField(max_length=64)  # ReferenceData code
    file = models.FileField(upload_to="vessel_documents/%Y/%m/")
    expires_at = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    reviewed_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_vessel_documents",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class VesselDefect(TenantScopedModel):
    """Crew/dispatcher-reported defect. An open CRITICAL defect makes the
    vessel non-dispatchable."""

    class Severity(models.TextChoices):
        MINOR = "minor", "Minor"
        MAJOR = "major", "Major"
        CRITICAL = "critical", "Critical"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        RESOLVED = "resolved", "Resolved"

    vessel = models.ForeignKey(Vessel, on_delete=models.CASCADE, related_name="defects")
    reported_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        related_name="reported_defects",
    )
    description = models.TextField()
    severity = models.CharField(max_length=16, choices=Severity.choices)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolution_notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
