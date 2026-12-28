"""Offline-verifiable ticket payloads — HMAC-SHA256 (PRD §11.1).

Format: ``WW1.<ticket_ref>.<booking_ref>.<trip_id>.<sig>`` — compact
enough for QR, verifiable against the downloaded manifest or directly
with the server key. The key is an env secret, never hardcoded (FR-16).
"""

import hmac
from hashlib import sha256

from django.conf import settings

PREFIX = "WW1"


def _key() -> bytes:
    return getattr(settings, "TICKET_SIGNING_KEY", None) or settings.SECRET_KEY.encode()


def sign_ticket_payload(ticket) -> str:
    body = f"{ticket.public_ref}|{ticket.booking.public_ref}|{ticket.trip_id}"
    sig = hmac.new(_key(), body.encode(), sha256).hexdigest()[:32]
    return f"{PREFIX}.{ticket.public_ref}.{ticket.booking.public_ref}.{ticket.trip_id}.{sig}"


def verify_ticket_payload(raw: str) -> dict | None:
    """Parse + verify a scanned payload. Returns the decoded claims or
    None on any malformed/forged input."""
    try:
        prefix, ticket_ref, booking_ref, trip_id, sig = raw.split(".")
    except ValueError:
        return None
    if prefix != PREFIX or not ticket_ref.startswith("tk_"):
        return None
    body = f"{ticket_ref}|{booking_ref}|{trip_id}"
    expected = hmac.new(_key(), body.encode(), sha256).hexdigest()[:32]
    if not hmac.compare_digest(expected, sig):
        return None
    return {
        "ticket_ref": ticket_ref,
        "booking_ref": booking_ref,
        "trip_id": trip_id,
    }
