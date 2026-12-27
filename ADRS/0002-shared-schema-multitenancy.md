# ADR-0002: Shared-schema tenancy enforced in the ORM

**Status:** Accepted
**Date:** 2026-12

## Context

Waterway is white-label multi-tenant: each ferry operator is a tenant
with its own staff, fleet, trips, sales and audit trail. Tenancy must
be total — a cross-tenant read is a data breach, not a bug.

## Decision

One schema, `operator_id` on every tenant row (`TenantScopedModel`).
Views must scope explicitly via `objects.for_operator(request.operator)`.
In tests, `TENANT_GUARD` hooks `QuerySet._fetch_all` and raises on any
*unscoped* evaluation — tenant leaks become test failures, not incident
reports.

## Alternatives considered

- **django-tenants schema-per-tenant.** Rejected — stronger isolation,
  but migrations multiply by tenant count, cross-tenant reporting gets
  painful, and the public-schema/shared-schema split fights DRF's
  request routing. The pilot needs dozens of tenants, not thousands of
  enterprise whales that justify schema ops.
- **Row-level security in Postgres.** Rejected for now — real defense
  in depth, but requires per-request connection user switching and
  makes the ORM invisible to the policy. Kept as a future hardening
  option; the model is already shaped for it (uniform `operator_id`).
- **Shared schema with filtering discipline only.** Rejected —
  discipline without enforcement is how cross-tenant bugs happen.
  `TENANT_GUARD` exists precisely because `.get(pk=)` slips through
  code review.

## Consequences

- Every tenant model carries `operator_id`; joins are unremarkable and
  reporting across tenants is possible for platform staff.
- Cross-tenant object IDs return 404, not 403 — existence isn't
  disclosed (asserted in `test_security_gates.py`).
- The guard only bites in tests; in production the protection is the
  `for_operator` convention plus `OperatorScopedPermission`. This is
  a deliberate test-time tripwire, not a runtime sandbox.
