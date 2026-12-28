"""Offline-capable devices + sync batches (15 doc).

PRD §12 scope for MVP: sales require connectivity; offline covers
manifest download, boarding validation, and event capture. This app
provides:

- ``SyncDevice`` — a registered scanner/phone. Revoking it remotely
  invalidates its cached manifests (they stop being refreshable, and the
  pull feed tells it to discard).
- ``SyncBatch`` — one client-generated batch upload. ``batch_id`` is the
  idempotency key: a retried push returns the stored per-event result,
  never re-applies.
"""

from django.db import models

from core.models import PublicIdMixin, TenantScopedModel


class SyncDevice(TenantScopedModel, PublicIdMixin):
    PUBLIC_REF_PREFIX = "dev_"

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        REVOKED = "revoked", "Revoked — device lost/untrusted"

    # Client-supplied stable identifier (hardware id / app install id).
    device_key = models.CharField(max_length=128)
    name = models.CharField(max_length=255)
    terminal = models.ForeignKey(
        "terminals.Terminal",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sync_devices",
    )
    registered_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        related_name="registered_devices",
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)
    last_sync_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["operator", "device_key"], name="uniq_device_key")
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.device_key})"


class SyncBatch(TenantScopedModel):
    """A pushed batch of offline events — the dedupe record."""

    class Status(models.TextChoices):
        APPLIED = "applied", "All events applied/deduped"
        PARTIAL = "partial", "Some events rejected"
        FAILED = "failed", "Rejected outright"

    device = models.ForeignKey(SyncDevice, on_delete=models.PROTECT, related_name="batches")
    batch_id = models.CharField(max_length=64)  # client-generated
    # Per-event outcome snapshot — replaying the batch returns this.
    results = models.JSONField(default=list)
    status = models.CharField(max_length=16, choices=Status.choices)
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-received_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["device", "batch_id"], name="uniq_sync_batch_per_device"
            )
        ]

    def __str__(self) -> str:
        return f"{self.device.device_key}:{self.batch_id}"
