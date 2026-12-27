# ADR-0003: Row lock + check constraint for seat capacity

**Status:** Accepted
**Date:** 2026-12

## Context

Two counter agents selling the last seat at adjacent windows must not
both succeed. Capacity is a correctness invariant, not a best-effort.

## Decision

`Trip.sold_count` is bumped inside `create_booking`'s transaction after
`SELECT … FOR UPDATE` on the trip row. A Postgres `CHECK
(sold_count <= capacity)` constraint is the backstop: even if the lock
ordering is wrong or a future write path forgets to lock, the database
refuses the overflow. `test_concurrency.py` proves it — five threads
racing a two-seat trip produce exactly two winners and three clean
validation errors.

## Alternatives considered

- **`UPDATE … SET sold_count = sold_count + n WHERE sold_count + n <= capacity`
  and check rows-affected.** Equivalent correctness, arguably cleaner —
  but it can't compose with the per-passenger ticket creation that also
  happens in the transaction, and the explicit lock reads more clearly
  in a code path auditors will trace.
- **Exclusion/range constraint on ticket counts.** Doesn't exist —
  Postgres can't constraint a count. Would need a seats table
  materialized per trip (one row per seat); rejected as schema weight
  for MVP, though it *is* the natural design if seat assignment
  (specific seat numbers) ever ships.
- **Redis counter.** Rejected — a second system in the consistency
  path; Redis failure modes become sold-seat failure modes.
- **Serializable isolation.** Rejected — full-transaction retries for a
  hot path that's contention-narrow; the row lock gives the same
  guarantee on exactly the contended resource.

## Consequences

- Booking holds the trip row lock for the duration of ticket creation —
  fine at ferry volumes; would need a seats-table redesign for
  high-fan-out event ticketing.
- `sold_count` is denormalized: `cancel_booking` decrements via `F()`,
  and the concurrency test + `trip_sold_within_capacity` constraint are
  what keep it honest.
- Vessel double-booking (a different invariant) uses the same
  defense-in-depth shape: a `tstzrange` **exclusion constraint** does
  the real work there, because "no overlapping windows" is exactly what
  exclusion constraints express.
