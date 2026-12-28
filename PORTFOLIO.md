# Waterway — Engineering Portfolio

**A multi-tenant ferry operations backend: booking, dispatch, boarding, payments,
and safety — built for offline-first terminals on African waterways.**

Django 5 / DRF · PostgreSQL · Celery + Redis · Docker · 148 tests · CI-green

> This document is the 5-minute technical tour — what the system does,
> which engineering problems it actually solves, and where the proof lives
> in the repository.

---

## At a glance

| | |
|---|---|
| **Domain** | White-label SaaS for passenger boat operators — guest ticketing, dispatch, signed offline tickets, cash reconciliation, safety holds, incident escalation |
| **Scale of build** | ~14.9k LOC Python (excl. migrations) · 20 domain apps · 91 API paths / 133 operations · 148 tests · 31 commits |
| **Tenancy** | Shared-schema multi-tenancy enforced *by construction* — a `TenantScopedModel` base makes unscoped queries impossible to write by accident |
| **The hard problems** | Race-safe capacity · offline-verifiable signed tickets · idempotent sync · append-only audit · human-in-the-loop security escalation |
| **API docs** | drf-spectacular OpenAPI at `/api/docs` — 122 schema components discovered by a custom AST-based `AutoSchema` ([`backend/core/schema.py`](backend/core/schema.py)) |
| **Ops readiness** | Prometheus `/metrics` endpoint · structured JSON request logs · `check --deploy` gate in tests · `pip-audit` in CI |
| **Decisions** | 8 ADRs in [`ADRS/`](ADRS/) — each lists the rejected alternatives and why they lost |

---

## What it does — the feature surface

Everything below is implemented, tested, and exposed over the API — not a
roadmap:

- **Operations & dispatch** — routes, terminals, schedule patterns that
  materialize into trips; vessel/crew assignment with overlap-conflict
  prevention; a role-gated trip state machine where every transition is
  audited
- **Booking & ticketing** — guest checkout (no passenger account), multi-ticket
  bookings, counter-assisted sales, cancellations/changes/resends, per-trip
  sales cutoffs, fares by passenger category, **cryptographically signed QR
  tickets**
- **Boarding & manifests** — scan/search validation, duplicate-boarding
  prevention, capacity enforced at booking *and* boarding layers, manifests
  versioned and locked at departure with audited corrections
- **Payments & reconciliation** — pluggable provider architecture,
  idempotent replay-resistant webhooks, refunds with approval workflow,
  **cash sessions**: counter shifts with expected-vs-counted variance —
  fraud control for cash-heavy terminals
- **Safety management** — configurable pre-departure checklists, mandatory
  checks that **block dispatch** until an authorized role resolves them,
  defect reporting → automatic maintenance hold, corrective actions tracked
  to closure
- **Security & trip accountability** — departure/arrival confirmation and
  en-route check-ins (web **and SMS** for feature-phone crews), overdue-trip
  detection, human-in-the-loop escalation to pre-authorized contacts,
  restricted incident reporting separating verified facts from unconfirmed
  reports
- **Offline-first terminals** — registered devices download encrypted,
  versioned, expiring manifests; boarding validates fully offline via signed
  payloads; queued events sync with client idempotency keys; device
  revocation invalidates cached manifests
- **White-label multi-tenancy** — per-operator branding (logo, palette,
  subdomain/custom domain), jurisdiction data (document types, regions,
  regulators) as configuration not code, strict tenant isolation at the
  data layer
- **Notifications & reporting** — branded email/SMS/WhatsApp templates with
  delivery tracking and fallback, quiet-content rules on lock screens,
  sales/reconciliation/utilization/safety reports, append-only audit trail

---

## The five problems worth reading about

### 1. Race-safe capacity — zero overbooking, ever

The last seat on a sailing is protected **below** the application layer:

- A PostgreSQL **exclusion constraint** prevents overlapping seat allocations
- `select_for_update()` row-locking serializes competing booking attempts
- The proof is a test, not a claim: concurrent booking attempts are fired at the
  same trip and the suite asserts **exactly one winner** — the losers get
  `409`, not a silent double-booking

**Why it matters:** this is the classic "check-then-act" race that most
portfolio projects get wrong. Application-level `if remaining > 0` loses
under concurrency; the constraint doesn't.

→ ADR: [`0003-capacity-locking-strategy.md`](ADRS/0003-capacity-locking-strategy.md)
(rejected: a seats table, Redis locks, serializable isolation)

### 2. Offline-first boarding — signed tickets, honest failure modes

Jetties have dead zones. The system treats offline as the normal case:

- QR payloads are **HMAC-SHA256 signed** with a per-operator key — a scanner
  with zero connectivity still distinguishes a real ticket from a forgery
- Registered devices cache encrypted, versioned manifests; scans apply
  locally and **queue to an outbox**
- Sync is **idempotent by protocol** — every event carries a client-generated
  key, so a retried upload is a no-op, not a duplicate boarding
- Conflicts (`applied` / `duplicate` / `rejected`) are surfaced in a tray —
  never silently merged

**The senior part:** ADR-0007 documents what the system deliberately does
*wrong* — device clock skew, the implicit TTL gap in revocation, a failure-mode
table — and what the fix would be. Designing honestly beats pretending
perfection.

→ ADR: [`0004-offline-ticket-signing.md`](ADRS/0004-offline-ticket-signing.md) ·
[`0007-offline-sync-consistency.md`](ADRS/0007-offline-sync-consistency.md)

### 3. Multi-tenancy by construction

Most tenant leaks come from a forgotten `.filter(operator=...)` in one view
out of ninety. Here, forgetting is not possible:

- `TenantScopedModel` carries the `operator` FK in the base class
- A **shared test mixin sweeps every ViewSet** for cross-tenant IDOR/BOLA
  leaks in CI — add a new endpoint and it is automatically probed for
  tenant escape
- Isolation is enforced at the data layer, so a bug in a view can't widen
  the blast radius

→ ADR: [`0002-shared-schema-multitenancy.md`](ADRS/0002-shared-schema-multitenancy.md)
(rejected: `django-tenants` schema-per-tenant, Postgres RLS)

### 4. Idempotency as a protocol, not a feature flag

Every mutating surface — bookings, payments, webhooks, boarding events,
offline sync — accepts client-generated idempotency keys:

- Double-submitting a payment form replays the original response
- Webhook replays from the payment provider are deduplicated
- Retried offline uploads after a connectivity drop are safe

This is the difference between "we handle retries" and "retries are a
protocol invariant."

→ ADR: [`0006-idempotency-keys.md`](ADRS/0006-idempotency-keys.md)

### 5. Safety-critical operations with a human in the loop

The domain is literal life-safety, and the design respects it:

- **Safety holds** block dispatch until an authorized role resolves them —
  a failed life-jacket count can't be overridden by a dispatcher's click
- **Overdue-trip detection** alerts a *person*; only a person escalates.
  The system deliberately never auto-dials emergency services — it says
  "trip overdue," never "attack detected"
- Manifests are **versioned and locked at departure**; corrections are
  appended, never rewritten
- An **append-only audit trail** covers every sensitive action, enforced
  at the model layer (no `UPDATE`/`DELETE` paths exist)

→ ADR: [`0005-append-only-audit.md`](ADRS/0005-append-only-audit.md)

---

## The security posture — proven, not asserted

Security claims are cheap; tests are not. The suite contains an
**executable threat→control matrix**: each threat is expressed as a test that
exercises the attack and asserts the control holds.

| Threat | Control | Proof |
|---|---|---|
| Cross-tenant IDOR/BOLA | `TenantScopedModel` + per-ViewSet sweep | Mixin applied to every ViewSet |
| Overbooking under race | Exclusion constraint + row lock | Concurrency test: exactly one winner |
| Ticket forgery offline | Per-operator HMAC-SHA256 | Tampered-payload rejection tests |
| Replay / double-submit | Idempotency keys | Replay-response equality tests |
| Deployed with DEBUG on / weak config | `check --deploy` gate | `test_deploy_gate.py` runs prod checks in CI |
| Vulnerable dependency shipped | `pip-audit` in CI | Blocks the build (caught Pillow 11.3 → 13.0) |
| Manifest rewrite | Insert-only audit + versioned locks | Update/delete attempts rejected |

The `pip-audit` gate already earned its keep: it caught 77 published CVEs in
`pillow==11.3.0` — the fix was a bump plus a **documented, dated exception**
for one unfixed upstream CVE, which is how real teams handle it.

---

## Architecture

A **modular monolith** — deliberately chosen over microservices for an
early-stage product (ADR-0001): one deployable, clear domain boundaries,
extraction possible later without paying the distributed-systems tax now.

```
backend/
├── config/               Django project, settings (base/dev/prod), URLs
├── core/                 tenancy, idempotency, money, references,
│                         observability, exception handling, AutoSchema
├── accounts/             users, memberships, roles, MFA
├── operators/            tenant root — documents, branding, settings
├── terminals/ routes/ schedules/   network + trip materialization
├── vessels/ crew/        fleet, capacity, documents, defects, credentials
├── trips/                dispatch, assignments, enforced state machine
├── bookings/ payments/   guest checkout, signed tickets, providers,
│                         webhooks, refunds, cash sessions
├── manifests/ offline/   boarding events, locked manifests, devices, sync
├── safety/               checklists, holds, corrective actions
├── incidents/ security_operations/   incident records, check-ins,
│                                     overdue alerts, escalation
├── notifications/ reporting/ audit/  branded comms, reports, audit trail
└── tests/                148 tests — unit, integration, concurrency, e2e,
                          security gates, schema validity, deploy gate
```

**Request pipeline:** `RequestObservabilityMiddleware` → per-request
Prometheus counter + latency histogram + one structured JSON log line
(`request_id`, route, status, `duration_ms`, tenant). Path labels are
normalized (`{id}`, `{n}`) so metrics cardinality can't blow up. In-process
registry — the multi-worker limitation is admitted in ADR-0008.

---

## API surface

- **91 paths / 133 operations / 122 schema components**, served as OpenAPI 3
  via drf-spectacular at `/api/schema/` (YAML), `/api/docs` (Swagger UI),
  `/api/redoc/`
- All ~90 views are plain `APIView` with serializers instantiated inline —
  stock introspection produced **529 "unable to guess serializer" errors**.
  The fix is [`WaterwayAutoSchema`](backend/core/schema.py): it parses each
  view's source via `ast` to discover request/response serializers from our
  own conventions, yielding **0 errors** without touching a single view.
  (Method-source inspection fails on decorated methods — the AST approach
  reads the class definition instead.)

## Verification culture

| Gate | What it proves |
|---|---|
| 148 pytest tests | Domain logic, e2e journey, concurrency, security matrix |
| `check --deploy` in CI | Prod config can't ship with warnings (this caught the spectacular integration — fixed and documented) |
| mypy strict-ish | Type errors on 202 files |
| ruff | Lint + format |
| `pip-audit` | No known-vulnerable dependency ships |
| Migration check | No missing migrations |

---

## Repo navigation for a reviewer

| You want to see | Go to |
|---|---|
| The concurrency proof | `backend/tests/` — concurrent-booking test |
| Tenant isolation sweep | `backend/tests/` — BOLA/IDOR mixin |
| The custom schema discovery | [`backend/core/schema.py`](backend/core/schema.py) |
| Metrics + structured logging | `backend/core/observability.py` |
| Why decisions were made | [`ADRS/`](ADRS/) — start with 0003 and 0007 |
| The API | run it → `http://localhost:8001/api/docs/` |
| The frontend vision | [`frontend/docs/`](frontend/docs/) + [`frontend/preview/`](frontend/preview/) |

---

*Stack: Python 3.12 · Django 5 · DRF · PostgreSQL 16 · Celery 5 · Redis 7 ·
Docker · pytest · mypy · ruff · drf-spectacular · GitHub Actions*
