# ADR-0004: HMAC-signed ticket payloads for offline verification

**Status:** Accepted
**Date:** 2026-12

## Context

Gate scanners must validate tickets with no connectivity — jetties have
bad signal; that's the whole reason the offline path exists. A forged
QR must fail verification on-device.

## Decision

Each ticket carries `qr_payload`: a dot-separated envelope
(`WW1.<ticket_ref>.<trip_id>.<nonce>.<hmac>`) where the signature is
HMAC-SHA256 over the claims with a server-side secret. Scanners verify
the signature locally against the operator key pinned in the manifest;
replay is handled by `(ticket, kind)` uniqueness + `client_event_id`
dedupe, not by the signature.

## Alternatives considered

- **JWT (RS256/ES256).** Rejected — asymmetric signatures would let us
  rotate public verification keys without shipping secrets to devices,
  but adds a JWT library dependency and clock/key-rotation machinery to
  devices that are Android phones on a jetty. If ticket verification
  ever goes fully third-party (venue-style scanners we don't control),
  asymmetric becomes worth it.
- **Opaque token + online lookup.** Rejected — defeats the purpose;
  the whole requirement is that verification works offline.
- **Encrypting the payload.** Rejected — the payload contains no
  secrets (ticket ref + trip id); authenticity is the requirement, not
  confidentiality. Keeping it readable makes debugging in the field
  possible.

## Consequences

- The signing secret lives server-side; operators' verification keys
  are distributed inside signed manifest payloads (ADR-0007 covers the
  trust chain).
- Forgery requires the server secret — tests flip every field of the
  payload and assert rejection (`test_qr_tampering_rejected`).
- A stolen device holds a verification key, not a signing key — it can
  verify, never mint. Revocation is the manifest feed (device → revoked
  manifest list), not key rotation in flight.
