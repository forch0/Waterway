# Waterway

**The operating system for passenger water transport.**

Waterway is a white-label, operator-first platform for managing and ticketing
passenger boat services — built for the realities of African waterways: weak
connectivity, cash-heavy sales, safety-critical operations, and routes where
knowing *who is on the water* is a matter of life and death.

> **Status:** Pre-build. Product specification and phased backend
> implementation plan are complete; active development begins from the
> foundation phase.

---

## Table of contents

- [The problem](#the-problem)
- [What Waterway does](#what-waterway-does)
- [Engineering highlights](#engineering-highlights)
- [Architecture](#architecture)
- [Tech stack](#tech-stack)
- [Project structure](#project-structure)
- [Getting started](#getting-started)
- [Roadmap](#roadmap)
- [Documentation](#documentation)
- [Security](#security)
- [License](#license)

---

## The problem

Passenger water transport operations are fragmented across paper ticket
books, handwritten manifests, phone calls, messaging apps and informal
dispatch. That makes it hard to answer basic operational questions:

- Which trips are scheduled, delayed, cancelled or completed?
- Which vessel and crew are assigned — and is the vessel within capacity?
- Who booked, who paid, who actually boarded?
- Were the required pre-departure checks done?
- Who should be contacted when a trip is overdue?
- What happened during an incident — and what was done about it?

These gaps cost revenue and passenger trust. They also make it harder to
account for people during an emergency. Waterway replaces the fragmentation
with one auditable operational record per journey.

## What Waterway does

### Operations & dispatch
- Route, terminal and schedule management with automated trip materialisation
- Vessel and crew assignment with overlap-conflict prevention
- Enforced trip status state machine — every transition role-gated and audited
- Dispatcher dashboard for today's trips, exceptions and readiness

### Booking & ticketing
- Guest checkout — no passenger account required
- Multi-ticket bookings (one reservation, many passengers)
- Counter-assisted sales for passengers without smartphones
- QR/barcode tickets with **cryptographically signed payloads**
- Cancellation, changes, resends and operator-configurable transfer rules
- Per-trip sales cutoffs and fare rules by passenger category

### Boarding & manifests
- Fast ticket scan/search validation with duplicate-boarding prevention
- Capacity enforcement at booking *and* boarding layers
- Versioned trip manifests, locked at departure, corrections fully audited
- Every manifest view/export logged — passenger data is never public

### Payments & reconciliation
- Pluggable payment-provider architecture (config-driven, not hardcoded)
- Verified, idempotent, replay-resistant webhooks
- First-class refunds with approval workflow
- **Cash sessions**: counter agents open/close shifts with expected-vs-counted
  reconciliation — fraud control for cash-heavy terminals

### Safety management
- Configurable pre-departure checklists per operator/route
- Mandatory checks block dispatch until resolved by an authorised role
- Vessel defect reporting → automatic maintenance hold
- Corrective actions tracked to verified closure
- Weather/flood advisory acknowledgements from authoritative sources only

### Security & trip accountability
- Departure/arrival confirmation and en-route check-ins (web **and SMS** —
  crews may carry feature phones)
- Automatic overdue-trip detection for departed trips only
- Human-in-the-loop escalation to pre-authorised contacts — the system says
  "trip overdue / confirmation missing", never "attack detected"
- Restricted incident reporting separating verified facts from unconfirmed
  reports; safety and security incidents are distinct domains
- Escalation-contact changes require re-authentication **and** second-person
  confirmation

### Offline-first terminals
- Registered devices download encrypted, versioned, expiring manifests
- Boarding validation works fully offline via signed payloads
- Queued events sync with client-generated idempotency keys; conflicts are
  surfaced, never silently merged
- Revoking a lost device invalidates its cached manifest server-side

### White-label multi-tenancy
- Every operator runs their own brand: logo, palette, subdomain or custom
  domain, branded tickets and notifications
- Jurisdiction-specific data — document types, regions, passenger categories,
  regulators, integrations — is configuration, never code
- Strict tenant isolation enforced at the data layer, not just the UI

### Notifications & reporting
- Branded email/SMS/WhatsApp templates with delivery tracking and channel
  fallback
- Quiet-content rules: no passenger lists or sensitive detail on lock screens
- Sales, reconciliation, utilisation, safety and accountability reports
- Append-only audit trail over every sensitive action

## Engineering highlights

The parts that make this more than CRUD:

- **Race-safe capacity** — the last seat is protected by database-level
  constraints and row locking, not application checks. Concurrent booking
  attempts are tested to produce exactly one winner. Zero overbooking, ever.
- **Offline-verifiable tickets** — QR payloads are HMAC-SHA256 signed with a
  per-operator key, so a boarding scanner with zero connectivity can still
  distinguish a real ticket from a forgery.
- **Idempotency as a protocol** — bookings, payments, webhooks, boarding
  events and offline sync all accept client-generated keys; retries and
  double-submits replay identically instead of duplicating.
- **Human-in-the-loop escalation** — overdue detection creates an alert for a
  person, and only a person escalates. The platform deliberately never
  auto-dials emergency services.
- **Tenant isolation by construction** — a `TenantScopedModel` base makes
  unscoped queries impossible to write by accident; a shared test mixin
  sweeps every ViewSet for cross-tenant IDOR/BOLA leaks in CI.
- **Immutable operational record** — manifests version, incidents append,
  audits are insert-only. History is never silently rewritten.
- **Fail-safe sync** — offline events carry client IDs, apply in timestamp
  order, and degrade to visible conflicts rather than corrupting state.
- **Observable by default** — every request lands in a Prometheus counter +
  latency histogram (`/metrics`) and a structured JSON log line; route
  labels are normalized so cardinality stays bounded.
- **Decisions are documented** — [`ADRS/`](ADRS/) records why each
  architectural choice won and what was rejected.

## Architecture

A **modular monolith** — deliberately chosen over microservices for an
early-stage product: simpler to build, test, deploy and reason about, with
clear domain boundaries that permit extraction later.

```
config/              Django project & settings
accounts/            users, memberships, roles, MFA
operators/           tenant root, documents, branding, settings
terminals/           jetties & authorised loading points
routes/              routes, schedules, fare rules
vessels/             fleet, capacity, documents, defects
crew/                crew profiles, credentials, availability
schedules/           service patterns → trip materialisation
trips/               dispatch, assignments, state machine
bookings/            guest bookings, signed tickets
payments/            providers, webhooks, refunds, cash sessions
manifests/           boarding events, locked manifests, devices
safety/              checklists, holds, corrective actions
incidents/           safety & security incident records
security_operations/ check-ins, overdue alerts, escalation
notifications/       branded templates, channels, fallback
reporting/           operational & financial reports
audit/               append-only audit trail
core/                tenancy, idempotency, money, references
```

## Tech stack

| Layer | Choice |
|---|---|
| Backend | Python 3.12+, Django 5.x, Django REST Framework |
| Datastore | PostgreSQL 16 (PostGIS-ready) |
| Cache/queue | Redis 7, Celery 5 + beat |
| Frontend | React + TypeScript, PWA (separate repo/phase) |
| Infra | Docker & Compose, managed Postgres, object storage |
| Quality | pytest, mypy, ruff, pip-audit, GitHub Actions |

## Project structure

```
Waterway/
├── backend/               # Django/DRF application — config/, domain apps,
│                          #   tests/, requirements/, Dockerfile, manage.py
├── frontend/              # React client (upcoming phase)
├── ADRS/                  # architecture decision records
├── docs/                  # internal — PRD & implementation plans (not in repo)
├── docker-compose.yml     # dev environment (db, redis, web, celery, beat)
├── Makefile               # setup / dev / test / lint / types / audit
└── .github/workflows/     # CI — lint, typecheck, migrations, tests, audit
```

## Getting started

```bash
cp backend/.env.example backend/.env
docker compose up --build
docker compose exec web python manage.py migrate
docker compose exec web python manage.py seed_demo
```

Or locally, without docker:

```bash
python -m venv .venv && .venv/Scripts/pip install -r backend/requirements/dev.txt
cd backend && ../.venv/Scripts/python manage.py runserver
```

Health check: `GET /healthz` · Metrics: `GET /metrics` · API root: `/api/v1/`

## Roadmap

| Phase | Focus |
|---|---|
| Foundation | Accounts, operators, terminals, routes, vessels, crew |
| Operations | Schedules, trips, assignments, safety checklists |
| Ticketing | Bookings, tickets, payments, manifests, boarding |
| Accountability | Check-ins, overdue alerts, incidents, notifications |
| Pilot | Offline sync, hardening, training, live corridor |
| Expansion | Multi-operator, new corridors, repeatable onboarding |

## Documentation

Detailed product requirements, market research and the 18-phase backend
implementation plan are maintained in `docs/` — kept private and out of this
repository intentionally.

## Security

Security is a foundational requirement, not a phase. See [SECURITY.md](SECURITY.md)
for the disclosure policy and hardening standards.

## License

Proprietary — see [LICENSE](LICENSE). All rights reserved.
