# ADR-0006: Idempotency keys with stored response replay

**Status:** Accepted
**Date:** 2026-12

## Context

Clients retry — mobile networks drop mid-booking, scanners re-upload
batches, payment providers re-deliver webhooks. "Retry-safe" has three
levels: dedupe (don't apply twice), safe (no corruption), and
replayable (client gets the *same* response back).

## Decision

Mutating endpoints accept `Idempotency-Key`. The `@idempotent`
decorator stores the response snapshot keyed on the key; a replayed
request returns the stored response verbatim — same status, same body —
instead of re-executing. Concurrent duplicates collide on the unique
key and get 409 rather than double-executing. Domain layers add their
own natural dedupe beneath this: `(ticket, kind)` uniqueness for
boardings, `provider_ref` uniqueness for webhooks, `batch_id` for sync
batches.

## Alternatives considered

- **Dedupe only (return 200 "already done").** Rejected — the client
  can't distinguish "my first attempt succeeded and I lost the
  response" from "someone else used this key." Returning the stored
  snapshot is the Stripe-style contract and it's the only one that
  makes retries indistinguishable from first attempts.
- **Request-body hash in the key.** Considered — catches "same key,
  different payload" abuse, but adds a failure mode for clients that
  legitimately vary whitespace/ordering. Skipped; the key+endpoint pair
  is the contract for now.
- **Idempotency only at the domain layer.** Rejected as insufficient —
  HTTP-level replay protection belongs at the boundary; domain-level
  uniqueness constraints remain as defense in depth underneath.

## Consequences

- `IdempotencyKey` rows accumulate — needs a retention sweeper (not
  yet built; flagged as follow-up).
- The decorator snapshots through `DjangoJSONEncoder`, so UUID/datetime
  response fields round-trip correctly.
- Tested end-to-end: replay returns byte-identical responses and
  `sold_count` stays 1 (`test_booking_create_replay_idempotent`).
