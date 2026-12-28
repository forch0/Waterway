"""Bookings, passenger records, tickets (09 doc).

- Guest checkout only — no passenger accounts (PRD §7.6, §9.3).
- One booking → many tickets, each tied to one PassengerRecord.
- Booking references are unguessable (``bk_`` public_ref — capability,
  not identity).
- Tickets carry an HMAC-signed QR payload verifiable offline (PRD §11.1).
"""

from django.db import models

from core.models import PublicIdMixin, TenantScopedModel
from core.money import validate_currency


class Booking(TenantScopedModel, PublicIdMixin):
    PUBLIC_REF_PREFIX = "bk_"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending payment"
        CONFIRMED = "confirmed", "Confirmed"
        CANCELLED = "cancelled", "Cancelled"

    class Channel(models.TextChoices):
        COUNTER = "counter", "Counter sale"
        ONLINE = "online", "Online guest checkout"

    trip = models.ForeignKey("trips.Trip", on_delete=models.PROTECT, related_name="bookings")
    channel = models.CharField(max_length=16, choices=Channel.choices)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    # Staff member who sold it; null = guest checkout.
    booked_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="bookings",
    )
    contact_name = models.CharField(max_length=255)
    contact_phone = models.CharField(max_length=32)
    total_minor = models.BigIntegerField(default=0)
    currency = models.CharField(max_length=3, validators=[validate_currency])

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["operator", "trip", "status"]),
            models.Index(fields=["contact_phone"]),
        ]

    def __str__(self) -> str:
        return self.public_ref


class PassengerRecord(TenantScopedModel):
    """One person on a booking — minimal PII (PRD §11.2)."""

    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name="passengers")
    full_name = models.CharField(max_length=255)
    phone = models.CharField(max_length=32, blank=True)
    # kind=passenger_category row in core.ReferenceData
    category = models.CharField(max_length=64, default="adult")
    # Optional next-of-kin — corridor-dependent per PRD open question.
    emergency_contact_name = models.CharField(max_length=255, blank=True)
    emergency_contact_phone = models.CharField(max_length=32, blank=True)

    def __str__(self) -> str:
        return self.full_name


class Ticket(TenantScopedModel, PublicIdMixin):
    """One ticket per passenger per trip. ``qr_payload`` is the
    HMAC-signed offline-verifiable token (PRD §11.1)."""

    PUBLIC_REF_PREFIX = "tk_"

    class Status(models.TextChoices):
        ISSUED = "issued", "Issued"
        BOARDED = "boarded", "Boarded"
        VOID = "void", "Void"
        REFUNDED = "refunded", "Refunded"

    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name="tickets")
    passenger = models.ForeignKey(PassengerRecord, on_delete=models.CASCADE, related_name="tickets")
    # Denormalised for manifest/boarding queries.
    trip = models.ForeignKey("trips.Trip", on_delete=models.PROTECT, related_name="tickets")
    fare_minor = models.BigIntegerField()
    currency = models.CharField(max_length=3, validators=[validate_currency])
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ISSUED)
    qr_payload = models.TextField(blank=True)
    boarded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["trip", "status"]),
            models.Index(fields=["booking", "status"]),
        ]

    def __str__(self) -> str:
        return self.public_ref
