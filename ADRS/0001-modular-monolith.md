# ADR-0001: Modular monolith over microservices

**Status:** Accepted
**Date:** 2026-12

## Context

Waterway needs ~15 domain modules (accounts, operators, routes, vessels,
trips, safety, bookings, payments, manifests, monitoring, incidents,
notifications, offline sync, reporting). Team size is one engineer;
the deployment target is a handful of ferry operators on modest
infrastructure.

## Decision

A single Django application, partitioned into apps that communicate
through `services.py` functions — never cross-app model imports in
views. Async work goes to Celery; the DB is one Postgres.

## Alternatives considered

- **Microservices (or "service-per-domain" early split).** Rejected —
  the complexity budget (distributed transactions between booking and
  payment, distributed idempotency, per-service tenancy) buys nothing
  at this scale. The seat-capacity invariant *requires* transactional
  consistency between `Trip.sold_count`, `Booking`, `Ticket`, and
  `Payment` — doing that across services means sagas and compensating
  writes for a problem a monolith solves with `transaction.atomic`.
- **Framework-heavy modularization (django-* apps marketplace,
  plugin system).** Rejected — plain Django apps with a services
  boundary give the same decoupling without a framework dependency.

## Consequences

- Cross-module boundaries are by convention (`services.py`), not
  enforced by the runtime. `TENANT_GUARD` enforces the tenancy boundary
  in tests; there is no equivalent linter for app boundaries yet.
- If a module outgrows the monolith (reporting is the likely first),
  the services boundary is the seam to split on.
- Celery gives async/scheduled work (overdue sweep, notification
  delivery) without splitting the deployable.
