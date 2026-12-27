# ADR-0007: Offline sync consistency model and its known failure modes

**Status:** Accepted
**Date:** 2026-12

## Context

Gate scanners on jetties lose connectivity for minutes to hours.
The MVP contract: **sales require connectivity; boarding validation
does not.** A device downloads a signed manifest, verifies QR payloads
locally (ADR-0004), records boarding events, and syncs when it can.
This ADR documents the consistency model honestly — including where it
breaks — because this is the subsystem where "works in the demo" and
"works at the jetty" diverge.

## The trust chain

```
server secret → signs ticket payload (HMAC, ADR-0004)
server        → signs manifest (sha256 checksum, versioned)
device        → pinned to operator, verifies both locally
```

A device that can verify a manifest's checksum trusts every ticket
payload inside it. Verification keys travel *inside* the manifest —
a revoked manifest takes the device offline-authority with it.

## The three dedupe layers (and why there are three)

| Layer | Key | Protects against |
|-------|-----|------------------|
| Batch upload | `SyncBatch.batch_id` | Retried push of the same batch |
| Event | `client_event_id` | Same scan in two batches (re-sync after partial failure) |
| Domain | unique `(ticket, kind)` | Same physical scan recorded through *any* path — online scanner, offline batch, manual entry |

The domain layer is the real guarantee; the first two are ergonomics
for the device. A scan that arrives through a path we haven't imagined
yet still can't duplicate. This layering is deliberate: dedupe at the
protocol level is a courtesy, dedupe at the storage level is the
invariant.

## Device clock skew — a real failure mode

Devices stamp `occurred_at` locally. A device with a wrong clock writes
wrong boarding timestamps into an audit-grade table. We accept the
client timestamp (it reflects the operator's experience of when the
scan happened) but the *server* `created_at` is also recorded — the
delta between the two is measurable skew. A future hardening step is a
skew check: reject or flag events whose client/server delta exceeds a
threshold, and surface persistent skew on the device health view.
Not built — logged as known debt.

## Manifest revocation — how offline authority dies

Revocation is a pull-model kill switch: the sync feed returns
`{manifests: [current...], revoked: […]}`; a device that sees its
pinned manifest in `revoked` must re-fetch or stop scanning. The API
goes further: a revoked manifest *download* returns 410.

**Known gap:** a device that never syncs never learns it was revoked.
Authority therefore has an implicit TTL = manifest freshness; for
higher-risk deployments we should add `manifest_max_age` to the device
policy so stale manifests expire on-device without needing a sync.

## What we deliberately did not build

- **Conflict resolution / CRDTs.** Two devices can scan the same
  ticket offline; the server dedupes by `(ticket, kind)` so boarding
  can't double-count — the *meaningful* conflicts (e.g., ticket voided
  online while a device boards it offline) resolve as "void wins on
  next manifest pull." There is no general merge machinery because the
  domain doesn't need it: boarding is a set, not a document.
- **Offline sales.** The capacity invariant (ADR-0003) cannot be held
  offline — two terminals could sell the same seat. If field research
  forces offline sales, the designed escape hatch is *capacity
  partitioning*: pre-allocate seat ranges per terminal, sync the
  partitions. Not built — explicitly out of MVP (PRD §12).
- **Vector clocks / causal ordering.** Overkill for append-only event
  ingestion with unique keys.

## Failure-mode summary (the honest list)

| Failure | Behaviour today | Severity |
|---------|-----------------|----------|
| Device clock wrong | wrong `occurred_at` persisted; server `created_at` preserves truth | Medium — skew check is the fix |
| Device never syncs after revoke | keeps honoring the revoked manifest until it does | Medium — needs on-device TTL |
| Stale manifest while seat added | device rejects a *valid* new ticket until next pull | Low — false-negative, not forgery |
| Ticket voided, device offline | device may still board it until manifest refresh | Low — bounded by manifest freshness |
| Sync endpoint flood after outage | batches processed serially; dedupe makes retries safe | Low — may need rate-limit tuning |

## Verification

`test_offline_sync.py` covers: batch replay returning stored results,
cross-batch `client_event_id` dedupe, revoked device rejecting pushes,
and the pull feed's manifest+revocation contract.
