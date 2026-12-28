"""Boarding + manifest orchestration (11 doc).

Boarding rule: a ticket boards once — the ``uniq_boarding_ticket_kind``
constraint is the backstop, and a re-scan of the same ticket returns the
existing event (idempotent, safe for scanner retries).
"""

import hashlib
import json

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from bookings.models import Booking, Ticket
from bookings.signing import verify_ticket_payload
from trips.models import Trip

from .models import BoardingEvent, Manifest

BOARDABLE_TRIP_STATUSES = (Trip.Status.BOARDING, Trip.Status.READY)


@transaction.atomic
def record_boarding(
    *,
    operator,
    qr_payload: str,
    trip: Trip | None = None,
    kind: str = BoardingEvent.Kind.BOARDED,
    scanned_by=None,
    device_id: str = "",
    client_event_id=None,
    occurred_at=None,
    source: str = BoardingEvent.Source.ONLINE,
) -> tuple[BoardingEvent, bool]:
    """Validate a scanned QR payload and record the event.

    Returns ``(event, created)`` — ``created=False`` means the scan was a
    replay/dedupe and the pre-existing event is returned.
    """
    claims = verify_ticket_payload(qr_payload)
    if claims is None:
        raise ValidationError("Invalid or forged ticket payload.")
    ticket = (
        Ticket.objects.for_operator(operator)
        .select_related("booking", "trip")
        .filter(public_ref=claims["ticket_ref"])
        .first()
    )
    if ticket is None or str(ticket.trip_id) != claims["trip_id"]:
        raise ValidationError("Ticket not found.")
    if trip is not None and ticket.trip_id != trip.id:
        raise ValidationError("Scanned ticket belongs to a different trip.")
    trip = ticket.trip

    # Idempotent re-scan: an existing (ticket, kind) event wins over all
    # status checks — scanner retries must not error (FR-14).
    existing = BoardingEvent.objects.for_operator(operator).filter(ticket=ticket, kind=kind).first()
    if existing is not None:
        return existing, False

    if ticket.booking.status != Booking.Status.CONFIRMED:
        raise ValidationError("Booking is not confirmed.")
    if kind == BoardingEvent.Kind.BOARDED:
        if trip.status not in BOARDABLE_TRIP_STATUSES:
            raise ValidationError(f"Trip is not boarding ({trip.status}).")
        if ticket.status != Ticket.Status.ISSUED:
            raise ValidationError(f"Ticket is not valid for boarding ({ticket.status}).")
    else:  # alighted requires a prior board
        if ticket.status != Ticket.Status.BOARDED:
            raise ValidationError("Ticket has not been boarded.")

    if client_event_id is not None:
        synced = (
            BoardingEvent.objects.for_operator(operator)
            .filter(client_event_id=client_event_id)
            .first()
        )
        if synced is not None:
            return synced, False

    try:
        event = BoardingEvent.objects.create(
            operator=operator,
            ticket=ticket,
            trip=trip,
            kind=kind,
            source=source,
            scanned_by=scanned_by,
            device_id=device_id,
            client_event_id=client_event_id,
            occurred_at=occurred_at or timezone.now(),
        )
    except IntegrityError:
        # Replay of the same (ticket, kind) — dedupe, don't double-count.
        existing = BoardingEvent.objects.for_operator(operator).get(ticket=ticket, kind=kind)
        return existing, False

    if kind == BoardingEvent.Kind.BOARDED:
        ticket.status = Ticket.Status.BOARDED
        ticket.boarded_at = event.occurred_at
        ticket.save(update_fields=["status", "boarded_at", "updated_at"])

    return event, True


def _manifest_payload(trip: Trip) -> dict:
    tickets = (
        Ticket.objects.for_operator(trip.operator)
        .filter(trip=trip, booking__status=Booking.Status.CONFIRMED)
        .exclude(status=Ticket.Status.VOID)
        .select_related("passenger")
        .order_by("created_at")
    )
    return {
        "trip": {
            "id": str(trip.id),
            "ref": trip.public_ref,
            "departure_at": trip.departure_at.isoformat(),
            "arrival_est": trip.arrival_est.isoformat(),
            "capacity": trip.capacity,
        },
        "tickets": [
            {
                "ref": t.public_ref,
                "name": t.passenger.full_name,
                "category": t.passenger.category,
                "status": t.status,
                "qr": t.qr_payload,
            }
            for t in tickets
        ],
    }


@transaction.atomic
def generate_manifest(trip: Trip, *, generated_by=None) -> Manifest:
    """Snapshot the passenger list — bumps version, supersedes prior."""
    payload = _manifest_payload(trip)
    checksum = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    latest = Manifest.objects.for_operator(trip.operator).filter(trip=trip).first()
    version = (latest.version + 1) if latest else 1
    Manifest.objects.for_operator(trip.operator).filter(
        trip=trip, status=Manifest.Status.CURRENT
    ).update(status=Manifest.Status.SUPERSEDED)
    return Manifest.objects.create(
        operator=trip.operator,
        trip=trip,
        version=version,
        payload=payload,
        checksum=checksum,
        generated_by=generated_by,
    )


@transaction.atomic
def revoke_manifest(manifest: Manifest, *, reason: str = "") -> Manifest:
    """Remote invalidation — offline devices must drop it on next sync."""
    manifest.status = Manifest.Status.REVOKED
    manifest.revoked_at = timezone.now()
    manifest.revoked_reason = reason
    manifest.save(update_fields=["status", "revoked_at", "revoked_reason", "updated_at"])
    return manifest
