# ADR-0005: Append-only audit log, no event sourcing

**Status:** Accepted
**Date:** 2026-12

## Context

Regulated-adjacent domain: payments, safety holds, boarding overrides,
manifest access. Every sensitive write needs a durable "who did what
when" that survives later edits.

## Decision

`AuditEvent` — append-only (no update/delete in admin, no service
mutation path). `audit()` infers actor, operator, object and request
context so call sites can't forget attribution. Queryable via a
restricted endpoint; retention handled by `purge_pii` which scrubs
*passenger* PII on old trips while the audit skeleton stays.

## Alternatives considered

- **django-simple-history / model shadow tables.** Rejected — it
  versions *rows*; we need to record *actions* (manifest downloaded,
  hold lifted, sudo granted) which are events, not state diffs.
- **Full event sourcing (state derived from event stream).** Rejected —
  massive complexity for zero requirement. The audit log is evidence,
  not the source of truth; domain tables remain authoritative.
- **Ship logs to an external SIEM only.** Rejected as the *primary*
  mechanism — the log must be queryable by the tenant's own auditors
  inside the product, not just by us. External export is a future
  integration, not a substitute.

## Consequences

- Audit rows are write-mostly, read-rarely — the natural first
  partitioning/archive candidate when the table grows.
- Auditors see actions; reconstructing "what did row X look like then"
  is not supported. If a regulator demands row history,
  django-simple-history on Payment/Refund is the compatible add-on —
  the two mechanisms compose.
- `audit()` swallows no context: actor/operator/request_id/IP land in
  every row, which is what makes the audit-log endpoint (owner +
  dispatcher only) meaningful.
