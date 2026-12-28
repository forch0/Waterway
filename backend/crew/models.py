"""Crew registry — captains, deckhands, credentials (06 doc).

Crew are records, not necessarily system users — SMS check-in (12) works
by phone without an account. ``user`` is an optional link for crew who do
authenticate.
"""

from django.db import models

from core.models import PublicIdMixin, TenantScopedModel


class CrewMember(TenantScopedModel, PublicIdMixin):
    PUBLIC_REF_PREFIX = "cr_"

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"

    full_name = models.CharField(max_length=255)
    phone = models.CharField(max_length=32)
    # kind=crew_role row in core.ReferenceData (captain, deckhand, …)
    crew_role = models.CharField(max_length=64)
    user = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="crew_profiles",
        help_text="Optional link to a staff account.",
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)

    class Meta:
        ordering = ["full_name"]
        indexes = [models.Index(fields=["operator", "phone"])]

    def __str__(self) -> str:
        return f"{self.full_name} ({self.crew_role})"


class CrewCredential(TenantScopedModel):
    """Licences/certificates — e.g. captain licence from ReferenceData
    document_type registry. Expiry is checked by dispatch (07)."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending review"
        VERIFIED = "verified", "Verified"
        REJECTED = "rejected", "Rejected"

    crew_member = models.ForeignKey(
        CrewMember, on_delete=models.CASCADE, related_name="credentials"
    )
    credential_type = models.CharField(max_length=64)  # ReferenceData code
    reference_number = models.CharField(max_length=64, blank=True)
    file = models.FileField(upload_to="crew_credentials/%Y/%m/", blank=True)
    expires_at = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    reviewed_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_credentials",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
