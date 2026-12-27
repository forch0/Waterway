"""Sync protocol (15 doc): batch push with per-event dedupe, manifest
pull feed with revocation list.

Idempotency contract (PRD §12/FR-14):
- ``batch_id`` dedupes the whole upload — a retried push returns the
  recorded per-event results, never re-executes.
- Each event's ``client_event_id`` dedupes at the BoardingEvent level,
  so an event present in two different batches still lands once.
"""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from manifests.models import BoardingEvent
from manifests.services import record_boarding

from .models import SyncBatch, SyncDevice


def get_device(operator, device_key: str) -> SyncDevice:
    device = SyncDevice.objects.for_operator(operator).filter(device_key=device_key).first()
    if device is None:
        raise ValidationError("Unknown device — register it first.")
    if device.status != SyncDevice.Status.ACTIVE:
        raise ValidationError("Device revoked — manifest data must be discarded.")
    return device


@transaction.atomic
def push_batch(
    *, operator, device_key: str, batch_id: str, events: list[dict]
) -> tuple[SyncBatch, bool]:
    """Apply a batch of offline events. Returns ``(batch, created)``;
    ``created=False`` means this is a replayed push returning the stored
    result snapshot."""
    device = get_device(operator, device_key)
    existing = (
        SyncBatch.objects.for_operator(operator).filter(device=device, batch_id=batch_id).first()
    )
    if existing is not None:
        return existing, False

    results = []
    failures = 0
    for event in events:
        kind = event.get("kind", BoardingEvent.Kind.BOARDED)
        client_event_id = event.get("client_event_id")
        try:
            record_boarding(
                operator=operator,
                qr_payload=event["qr_payload"],
                kind=kind,
                device_id=device_key,
                client_event_id=client_event_id,
                occurred_at=event.get("occurred_at"),
                source=BoardingEvent.Source.OFFLINE_SYNC,
            )
            results.append({"client_event_id": str(client_event_id or ""), "status": "applied"})
        except ValidationError as exc:
            failures += 1
            results.append(
                {
                    "client_event_id": str(client_event_id or ""),
                    "status": "rejected",
                    "reason": "; ".join(exc.messages),
                }
            )

    batch = SyncBatch.objects.create(
        operator=operator,
        device=device,
        batch_id=batch_id,
        results=results,
        status=(
            SyncBatch.Status.FAILED
            if failures == len(events)
            else SyncBatch.Status.PARTIAL
            if failures
            else SyncBatch.Status.APPLIED
        ),
    )
    device.last_sync_at = timezone.now()
    device.save(update_fields=["last_sync_at", "updated_at"])
    return batch, True


def sync_feed(operator, *, device_key: str) -> dict:
    """What a device needs to refresh its offline state:
    current manifests per trip + revoked versions to discard."""
    device = get_device(operator, device_key)
    from manifests.models import Manifest

    manifests = (
        Manifest.objects.for_operator(operator)
        .select_related("trip")
        .order_by("trip_id", "-version")
    )
    current, revoked = {}, []
    for m in manifests:
        key = str(m.trip_id)
        if m.status == Manifest.Status.CURRENT and key not in current:
            current[key] = {
                "manifest_id": str(m.id),
                "version": m.version,
                "checksum": m.checksum,
                "payload": m.payload,
            }
        elif m.status == Manifest.Status.REVOKED:
            revoked.append({"trip_id": key, "version": m.version})
    device.last_sync_at = timezone.now()
    device.save(update_fields=["last_sync_at", "updated_at"])
    return {"manifests": list(current.values()), "revoked": revoked}
