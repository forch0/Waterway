"""Payments, refunds, and counter cash sessions (10 doc).

- Provider code comes from ReferenceData (``kind=payment_provider``) —
  gateways are configuration, not code (FR-16).
- Cash is the dominant tender at counters: every cash payment sits inside
  an open ``CashSession`` so the till reconciles at close (PRD §7.8).
- Refunds are first-class records with an approval trail.
"""

from django.db import models

from core.models import PublicIdMixin, TenantScopedModel
from core.money import validate_currency


class Payment(TenantScopedModel, PublicIdMixin):
    PUBLIC_REF_PREFIX = "pay_"

    class Status(models.TextChoices):
        INITIATED = "initiated", "Initiated"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"
        REFUNDED = "refunded", "Refunded"
        PARTIALLY_REFUNDED = "partially_refunded", "Partially refunded"

    booking = models.ForeignKey(
        "bookings.Booking", on_delete=models.PROTECT, related_name="payments"
    )
    provider = models.CharField(max_length=64)  # ReferenceData code
    amount_minor = models.BigIntegerField()
    currency = models.CharField(max_length=3, validators=[validate_currency])
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.INITIATED)
    provider_ref = models.CharField(
        max_length=128,
        blank=True,
        help_text="Gateway transaction id — webhook idempotency key.",
    )
    recorded_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recorded_payments",
    )
    cash_session = models.ForeignKey(
        "CashSession",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payments",
    )
    confirmed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "provider_ref"],
                condition=models.Q(provider_ref__gt=""),
                name="uniq_provider_ref",
            )
        ]
        indexes = [models.Index(fields=["operator", "booking"])]


class Refund(TenantScopedModel, PublicIdMixin):
    PUBLIC_REF_PREFIX = "rf_"

    class Status(models.TextChoices):
        REQUESTED = "requested", "Requested"
        APPROVED = "approved", "Approved"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"

    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name="refunds")
    booking = models.ForeignKey(
        "bookings.Booking", on_delete=models.PROTECT, related_name="refunds"
    )
    amount_minor = models.BigIntegerField()
    reason = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.REQUESTED)
    requested_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        related_name="requested_refunds",
    )
    approved_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_refunds",
    )
    processed_at = models.DateTimeField(null=True, blank=True)
    provider_ref = models.CharField(max_length=128, blank=True)

    class Meta:
        ordering = ["-created_at"]


class CashSession(TenantScopedModel):
    """A counter agent's till — open → transact → close + reconcile."""

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        CLOSED = "closed", "Closed"

    agent = models.ForeignKey(
        "accounts.User",
        on_delete=models.PROTECT,
        related_name="cash_sessions",
    )
    terminal = models.ForeignKey(
        "terminals.Terminal",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="cash_sessions",
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)
    opened_at = models.DateTimeField(auto_now_add=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    opening_float_minor = models.BigIntegerField(default=0)
    declared_closing_minor = models.BigIntegerField(null=True, blank=True)
    expected_closing_minor = models.BigIntegerField(null=True, blank=True)
    variance_minor = models.BigIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["-opened_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["operator", "agent"],
                condition=models.Q(status="open"),
                name="uniq_open_session_per_agent",
            )
        ]
