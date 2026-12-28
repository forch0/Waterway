"""Boarding events + versioned manifests (11 doc).

- ``BoardingEvent`` — one row per scan; unique (ticket, kind) means a
  ticket can only board/alight once — replays are deduped, not doubled.
- ``Manifest`` — an immutable, checksummed snapshot of who should be
  aboard a trip. Regenerating bumps ``version`` and supersedes the old
  one; prior versions are retained for audit and remote invalidation
  (PRD §7.7, §11.3).
"""

from django.db import models

from core.models import PublicIdMixin, TenantScopedModel


class BoardingEvent(TenantScopedModel, PublicIdMixin):
    PUBLIC_REF_PREFIX = "bev_"

    class Kind(models.TextChoices):
        BOARDED = "boarded", "Boarded"
        ALIGHTED = "alighted", "Alighted"

    class Source(models.TextChoices):
        ONLINE = "online", "Live scan"
        OFFLINE_SYNC = "offline_sync", "Offline device sync"

    ticket = models.ForeignKey(
        "bookings.Ticket", on_delete=models.PROTECT, related_name="boarding_events"
    )
    trip = models.ForeignKey("trips.Trip", on_delete=models.PROTECT, related_name="boarding_events")
    kind = models.CharField(max_length=16, choices=Kind.choices)
    source = models.CharField(max_length=16, choices=Source.choices, default=Source.ONLINE)
    scanned_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="boarding_events",
    )
    # Identifies the scanning device — populated by offline sync (15).
    device_id = models.CharField(max_length=64, blank=True)
    # Client-supplied dedupe key for offline/queued scans (PRD FR-14).
    client_event_id = models.UUIDField(null=True, blank=True)
    # When the scan happened on the device clock — may precede sync.
    occurred_at = models.DateTimeField()

    class Meta:
        ordering = ["occurred_at"]
        constraints = [
            models.UniqueConstraint(fields=["ticket", "kind"], name="uniq_boarding_ticket_kind"),
            models.UniqueConstraint(
                fields=["operator", "client_event_id"],
                name="uniq_boarding_client_event",
                condition=models.Q(client_event_id__isnull=False),
            ),
        ]
        indexes = [models.Index(fields=["trip", "kind"])]

    def __str__(self) -> str:
        return f"{self.ticket.public_ref} {self.kind}"


class Manifest(TenantScopedModel, PublicIdMixin):
    """Immutable passenger list snapshot for a trip (PRD §7.7).

    ``payload`` holds exactly what an offline scanner needs: the trip
    header plus each ticket's ref, holder name, category and signed QR
    string — so verification is a signature match, never a PII lookup.
    ``checksum`` is sha256 of the canonical payload; devices pin it.
    """

    PUBLIC_REF_PREFIX = "man_"

    class Status(models.TextChoices):
        CURRENT = "current", "Current"
        SUPERSEDED = "superseded", "Superseded"
        REVOKED = "revoked", "Revoked — remote invalidation"

    trip = models.ForeignKey("trips.Trip", on_delete=models.PROTECT, related_name="manifests")
    version = models.PositiveIntegerField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.CURRENT)
    payload = models.JSONField(default=dict)
    checksum = models.CharField(max_length=64)
    generated_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="manifests",
    )
    # Remote invalidation (PRD §12): devices must discard on next sync.
    revoked_at = models.DateTimeField(null=True, blank=True)
    revoked_reason = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-version"]
        constraints = [
            models.UniqueConstraint(fields=["trip", "version"], name="uniq_manifest_trip_version")
        ]
        indexes = [models.Index(fields=["trip", "status"])]

    def __str__(self) -> str:
        return f"{self.trip} v{self.version}"
