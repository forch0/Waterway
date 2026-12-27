# Architecture Decision Records

Significant decisions, the alternatives considered, and why they lost.
Written to be read — each one answers "why does the code look like this?"

| ADR | Decision | Status |
|-----|----------|--------|
| [0001](0001-modular-monolith.md) | Modular monolith over microservices | Accepted |
| [0002](0002-shared-schema-multitenancy.md) | Shared-schema tenancy enforced in the ORM | Accepted |
| [0003](0003-capacity-locking-strategy.md) | Row lock + check constraint for seat capacity | Accepted |
| [0004](0004-offline-ticket-signing.md) | HMAC-signed ticket payloads for offline verification | Accepted |
| [0005](0005-append-only-audit.md) | Append-only audit log, no event sourcing | Accepted |
| [0006](0006-idempotency-keys.md) | Idempotency keys with stored response replay | Accepted |
| [0007](0007-offline-sync-consistency.md) | Offline sync consistency model + known failure modes | Accepted |
| [0008](0008-in-process-metrics.md) | In-process metrics registry over vendor SDKs | Accepted |
