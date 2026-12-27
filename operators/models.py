"""Operator — the tenant root — plus its configuration surface.

docs/backend/04: onboarding document register, white-label branding,
key/value operator settings and verified escalation contacts — all data,
never code (FR-16).
"""

from typing import ClassVar

from django.core.validators import RegexValidator
from django.db import models

from core.models import TenantScopedModel, TimeStampedModel

hex_color = RegexValidator(r"^#(?:[0-9a-fA-F]{3}){1,2}$", "Enter a hex colour, e.g. #1A7F5A.")


class Operator(TimeStampedModel):
    """A licensed passenger water transport business (tenant)."""

    class Status(models.TextChoices):
        ONBOARDING = "onboarding", "Onboarding"
        ACTIVE = "active", "Active"
        SUSPENDED = "suspended", "Suspended"

    ALLOWED_TRANSITIONS: ClassVar[dict[str, set[str]]] = {
        Status.ONBOARDING: {Status.ACTIVE, Status.SUSPENDED},
        Status.ACTIVE: {Status.SUSPENDED},
        Status.SUSPENDED: {Status.ACTIVE},
    }

    name = models.CharField(max_length=255)
    slug = models.SlugField(max_length=64, unique=True)
    registration_number = models.CharField(max_length=64, blank=True)
    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(max_length=32, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ONBOARDING)
    timezone = models.CharField(max_length=64, default="Africa/Lagos")
    currency = models.CharField(max_length=3, default="NGN")

    class Meta:
        ordering = ["name"]

    def can_transition_to(self, status: str) -> bool:
        return status in self.ALLOWED_TRANSITIONS.get(self.status, set())

    def __str__(self) -> str:
        return self.name


class OperatorDocument(TenantScopedModel):
    """Onboarding/compliance evidence — the document register (PRD §7.1)."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending review"
        VERIFIED = "verified", "Verified"
        REJECTED = "rejected", "Rejected"

    # kind=document_type rows in core.ReferenceData — data, not enum (FR-16)
    document_type = models.CharField(max_length=64)
    file = models.FileField(upload_to="operator_documents/%Y/%m/")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    notes = models.TextField(blank=True)
    uploaded_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        related_name="uploaded_documents",
    )
    reviewed_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_documents",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.operator.slug}:{self.document_type}"


class OperatorBranding(TimeStampedModel):
    """White-label identity — passenger-facing surfaces carry the
    operator's brand, not Waterway's (PRD §4.3, §15)."""

    operator = models.OneToOneField(Operator, on_delete=models.CASCADE, related_name="branding")
    display_name = models.CharField(max_length=255, blank=True)
    logo = models.ImageField(upload_to="branding/logos/", blank=True)
    primary_color = models.CharField(max_length=7, validators=[hex_color], blank=True)
    secondary_color = models.CharField(max_length=7, validators=[hex_color], blank=True)
    custom_domain = models.CharField(max_length=255, blank=True)
    support_email = models.EmailField(blank=True)
    support_phone = models.CharField(max_length=32, blank=True)

    def __str__(self) -> str:
        return f"branding:{self.operator.slug}"


class OperatorSetting(TenantScopedModel):
    """Per-operator configuration — fares defaults, booking cutoff,
    notification template overrides, locale. Unique per (operator, key)."""

    key = models.SlugField(max_length=64)
    value = models.JSONField(default=dict)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["operator", "key"], name="uniq_operator_setting")
        ]

    def __str__(self) -> str:
        return f"{self.operator.slug}:{self.key}"


class EscalationContact(TenantScopedModel):
    """Who to call when a trip goes overdue (PRD §7.10).

    Mutations require sudo re-auth and emit audit events; ``verified_at``
    records out-of-band confirmation by platform staff (§11.3).
    """

    operator = models.ForeignKey(
        "operators.Operator",
        on_delete=models.CASCADE,
        related_name="escalation_contacts",
    )
    name = models.CharField(max_length=255)
    phone = models.CharField(max_length=32)
    email = models.EmailField(blank=True)
    priority = models.PositiveSmallIntegerField(default=1)
    verified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["priority", "name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.operator.slug})"
