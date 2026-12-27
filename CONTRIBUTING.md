# Contributing to Waterway

Internal contribution standards. This is a proprietary, pre-launch codebase —
external contributions are not currently accepted.

## Ground rules

These are non-negotiable and enforced in review and CI:

1. **Tenant isolation.** Every operator-owned record is scoped to an
   `operator` FK and queried through the tenant-scoped managers. Never write
   a queryset that can cross operators. The shared `TenantIsolationMixin`
   test must pass for every new ViewSet.
2. **Nothing hardcoded.** Document types, regions, fare categories,
   notification templates and branding come from reference data and
   `OperatorSetting` — never code constants (FR-16).
3. **Idempotency.** Any endpoint that can be retried (bookings, payments,
   boarding, sync) accepts a client-generated idempotency key and dedupes.
4. **Audit the sensitive stuff.** Write `AuditEvent` through the `audit()`
   helper — never ad hoc — for all sensitive mutations.
5. **No secrets, no PII in logs.** Ever.
6. **Money is integers.** Minor units + ISO currency code. No floats, no
   `DecimalField` for money.
7. **State transitions are centralised.** Trip status changes go through the
   state machine's transition table — no scattered `status = "departed"`.

## Workflow

- Branch: `feat/<scope>-<slug>`, `fix/<scope>-<slug>`
- Commits: imperative, scoped, explaining *why* — e.g.
  `bookings: enforce capacity via row lock to prevent concurrent oversell`
- PR checklist:
  - [ ] `ruff check` and `mypy` clean
  - [ ] `pytest` green, including new tests for the change
  - [ ] Permissions/role coverage for new endpoints
  - [ ] Audit events for new sensitive writes
  - [ ] No secrets, no PII in logs, no migrations missing
  - [ ] Docstring/API doc updated where contract changed

## Code style

- `ruff` for lint + format; `mypy --strict`-leaning typing on new modules
- Domain logic lives in `services.py`/model methods, not views or
  serializers — views orchestrate, services decide
- Every module's doc names the PRD section it implements where applicable

## Testing expectations

- New capacity/payment/sync logic **requires** a concurrency or replay test,
  not just a happy-path test.
- New endpoints require a cross-tenant denial test.
- State machines require transition-matrix tests (legal *and* illegal edges).
