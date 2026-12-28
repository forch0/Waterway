# Changelog

All notable changes to this project are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versioning follows [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- OpenAPI docs via drf-spectacular — `/api/docs/` (Swagger UI),
  `/api/redoc/`, `/api/schema/`; 91 paths / 133 operations. Custom
  `core.schema.WaterwayAutoSchema` discovers request/response
  serializers from APIView method bodies via AST (the codebase
  instantiates serializers inline rather than declaring
  `serializer_class`) — full coverage without per-view annotations
- Monorepo layout: all Django code under `backend/` (manage.py, config/,
  domain apps, tests, requirements, pyproject, Dockerfile, .env);
  `frontend/` stubbed for the upcoming React client. Root Makefile now
  orchestrates into `backend/`; compose build context/volumes/env_file
  and CI working-directory repointed; `.env` lives beside `manage.py`
  (`backend/.env`); web port mapped to 8001 (host 8000 conflict)
- `pillow` bumped 11.3.0 → 13.0.0 (76 published CVEs); pip-audit CI
  gate carries a documented `--ignore-vuln` for CVE-2026-137940, which
  has no upstream fix in any released version
- `core` app — `TimeStampedModel`, `TenantScopedModel` with guarded
  unscoped-evaluation (TENANT_GUARD), `PublicIdMixin`, `IdempotencyKey` +
  `@idempotent` decorator, `ReferenceData` registry, money helpers,
  request-ID and operator-context middleware, `OperatorScopedPermission`,
  uniform `{"error": ...}` exception envelope
- `audit` app — append-only `AuditEvent` + `audit()` service, read-only admin
- `accounts` app — custom `User` (email login), `PlatformUser`,
  `OperatorMembership`, `TerminalAssignment`, `StaffInvitation`
- `terminals` app — minimal `Terminal` (FK target; extended in phase 05)
- Operator configuration surface (phase 04): `OperatorDocument` register
  with platform review workflow, `OperatorBranding` (white-label),
  `OperatorSetting` key/value config, `EscalationContact` register
- Platform onboarding APIs: operator create, status state machine
  (onboarding → active ↔ suspended), document verify/reject
- `SudoForMutationsMixin` — reads stay open, mutations require re-auth
  (applied to branding and escalation-contact surfaces)
- `routes` app (phase 05): `Route` (unique operator endpoints, dormant
  `RouteStop` segment schema), `FareRule` with effective-dating overlap
  validation
- `schedules` app: `ServiceSchedule` weekly templates (portable JSON
  `days_of_week`) + `ScheduleException` dated cancellations
- `Terminal` geo fields (decimal lat/lng — GDAL-free; PostGIS upgrade path)
- `OperatorScopedPermission.read_roles` — per-method role matrix
  (reads open to members, writes gated to owner/dispatcher)
- `vessels` app (phase 06): fleet registry with `is_dispatchable` rule
  (active + no open critical defect), document register with
  in-operator review, crew-reportable defect log
- `crew` app: `CrewMember` records (no account required — SMS check-in
  path), optional user link validated against active membership,
  `CrewCredential` licence register with review workflow
- `trips` app (phase 07): full state machine
  (scheduled→boarding→ready→departed→arrived→closed, cancellable),
  vessel double-booking prevented by a Postgres exclusion constraint on
  a denormalised `tstzrange` window (`btree_gist`), crew assignment with
  cross-trip overlap checks, readiness gate (dispatchable vessel +
  required crew roles from ReferenceData, not hardcoded), schedule
  materialisation honouring days-of-week and dated exceptions
- `safety` app (phase 08): checklist templates (vessel-type scoped),
  per-trip runs with note-required-on-fail rules, corrective actions
  auto-spawned on failure, safety holds that block departure until
  lifted; departure gate applies only where a template is configured
- `bookings` app (phase 09): guest checkout (no accounts) + counter
  sales, Booking→many-Tickets→PassengerRecord, unguessable `bk_`/`tk_`
  refs, per-trip capacity enforced by locked counter + check constraint,
  sales cutoff, cancellation releasing held seats, HMAC-SHA256 signed QR
  payloads verifiable offline, idempotent creation on both surfaces
- `payments` app (phase 10): `PaymentAttempt` with provider abstraction
  (`providers.py` — cash recorded server-side, external providers behind a
  registry interface), webhook confirmation endpoint (signature-verified,
  idempotent on reference), `Refund` records linked to attempts,
  `CashSession` open/close till reconciliation per counter agent —
  cash payments require an open till
- `manifests` app (phase 11): `BoardingEvent` scans via signed QR —
  unique (ticket, kind) + `client_event_id` dedupe make replays and
  offline retries idempotent; `Manifest` versioned checksummed snapshots
  (sha256) that supersede on regenerate, revoke for remote invalidation
  (410), download restricted to owner/dispatcher and access-logged
- `security_operations` app (phase 12): `TripCheckIn` web + feature-phone
  SMS check-ins via per-assignment unguessable `sms_code`; `OverdueAlert`
  raised only for departed trips past `arrival_est` + per-operator grace
  (`OperatorSetting`, default 15m) — never-departed trips can't false-
  alarm; `arrived_safe` auto-resolves, otherwise human ack/resolve;
  Celery beat sweep every minute + manual scan endpoint
- `incidents` app (phase 13): `Incident` restricted reporting —
  unverified reports explicitly become *verified incidents* (who/when
  kept), resolve/dismiss lifecycle, owner/dispatcher reads only;
  `RouteNotice` public feed — expiry is required and expired/unpublished
  notices never leak; white-label unauthenticated public endpoint
- `notifications` app (phase 14): registered template codes as the
  quiet-content boundary (operators override wording, can't invent
  codes); `NotificationTemplate` white-label overrides; `Notification`
  delivery journal with preferred-channel-then-fallback delivery
  (carrier DND scenario covered); Celery task dispatch; wired into
  booking confirmation and overdue-alert escalation contacts
- `offline` app (phase 15): `SyncDevice` registry with remote revocation;
  `SyncBatch` push — `batch_id` dedupes the upload, `client_event_id`
  dedupes events across batches (replay returns stored results, never
  re-applies); pull feed = current manifests + revocation list
- `reporting` app (phase 16): computed operations summary (trips, sales,
  revenue, boardings, alerts, incidents over a back-and-forward window),
  per-trip closeout dossier (capacity/boarded/revenue/manifest checksum),
  queryable audit log endpoint restricted to owner/dispatcher, and
  `purge_pii` retention command — passenger PII is anonymised past the
  window while operational records stay
- Request observability: `RequestObservabilityMiddleware` records a
  Prometheus counter + latency histogram per route (path-normalized to
  bound label cardinality) and emits one structured JSON log line per
  request (`waterway.request` logger); `/metrics` scrape endpoint;
  `/healthz`+`/metrics` excluded from instrumentation (ADR-0008)
- `ADRS/` — eight architecture decision records covering monolith-vs-
  services, tenancy enforcement, capacity locking, offline ticket
  signing, audit design, idempotency replay, the offline consistency
  model's known failure modes, and in-process metrics
- Testing + deployment gate (phase 18): threaded concurrency proof —
  5 racers for a 2-seat trip → exactly 2 wins, `sold_count` never
  exceeds capacity, losers get clean validation errors; end-to-end
  operational journey test (dispatch → till → sale → cash → manifest →
  board → close → dossier → report → reconcile); `seed_demo` command;
  `manage.py check --deploy` asserted clean under prod settings in CI
- `SECURE_HSTS_SECONDS` raised to 1 year (deploy-check W004)
- Security compliance gate (phase 17): executable threat→control test
  matrix — login throttling, MFA enforcement on privileged roles,
  cross-tenant isolation, unguessable public refs, booking idempotency
  replay, signed manifest revocation, and prod-settings hardening flags
  asserted from source
- `Trip.transition` now updates only transition-owned fields — a
  full-instance save could clobber concurrent `sold_count` writes
- Session auth endpoints: login/logout/me/confirm (sudo), throttled
- TOTP MFA via django-otp: enrol/verify/disable endpoints + middleware
  enforcing enrolment for privileged identities (owners, platform staff)
- Sudo re-authentication (`RequireSudo`) gating role/status changes
- Membership + staff invitation APIs with unguessable `inv_` tokens;
  invitation accept creates account + active membership atomically
- `OperatorScopedPermission` resolves operator from URL kwargs and
  enforces active membership + `required_roles` (platform staff exempt)
- Nigeria reference data fixture + `seed_reference_data` command
  (ORM `update_or_create` — idempotent, auto-timestamp safe)
- Django 5.2 project scaffold (`config/`) with split settings
  (base/dev/test/prod), Celery app, DRF baseline config, `/healthz` and
  `/api/v1/version` endpoints
- Docker Compose dev environment: web, PostGIS 16, Redis 7, Celery worker
  and beat; multi-stage non-root Dockerfile
- Locked dependency sets (`requirements/base|dev|prod.txt`) —
  pip-audit clean
- Tooling: ruff, mypy + django-stubs/drf-stubs, pytest + pytest-django,
  coverage, pre-commit, Makefile
- CI workflow (GitHub Actions): lint → typecheck → migrations check →
  tests → dependency audit, with Postgres/Redis services
- Product Requirements Document v1.2 — operator-first platform scope,
  white-label multi-tenancy, offline strategy, security & privacy model
- Backend implementation plan — 18 phased engineering documents covering
  scaffold, tenancy, RBAC, all domain modules, offline sync, security
  hardening and pilot go-live criteria
- Repository skeleton: README, LICENSE (proprietary), SECURITY, CONTRIBUTING,
  .gitignore

### Decisions

- Modular monolith on Django 5 + DRF + PostgreSQL + Redis + Celery
- Guest-only passenger checkout — no passenger accounts in MVP
- Online-only ticket sales for MVP; offline mode covers manifest download,
  boarding validation and event capture via signed QR payloads
- Point-to-point routes for MVP; schema reserved for RouteStop segments
- Human-in-the-loop escalation only — no automated emergency dispatch
