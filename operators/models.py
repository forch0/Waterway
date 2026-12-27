"""Operator — the tenant root.

Extended in docs/backend/04 with documents, branding and settings.
This phase adds only the fields other apps need as FK targets.
"""

from django.db import models

from core.models import TimeStampedModel


class Operator(TimeStampedModel):
    """A licensed passenger water transport business (tenant)."""

    class Status(models.TextChoices):
        ONBOARDING = "onboarding", "Onboarding"
        ACTIVE = "active", "Active"
        SUSPENDED = "suspended", "Suspended"

    name = models.CharField(max_length=255)
    slug = models.SlugField(max_length=64, unique=True)
    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(max_length=32, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ONBOARDING)
    timezone = models.CharField(max_length=64, default="Africa/Lagos")
    currency = models.CharField(max_length=3, default="NGN")

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name
