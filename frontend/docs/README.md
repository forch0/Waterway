# Waterway Frontend — Design & Build Docs

Working documentation for the Waterway web client. Every page, component,
state and asset decision is specified here *before* code — the frontend
equivalent of the backend's phased implementation docs.

## The product we're building

Two surfaces, one client codebase:

1. **Public storefront** (`/`, `/o/<slug>/…`) — marketing + guest booking
   funnel + self-service booking lookup + service notices. Branded
   per-operator (white-label: logo, accent color, contact info) since
   Waterway is multi-tenant. Mobile-first — most passengers buy on a phone
   on the way to the jetty.
2. **Operator portal** (`/app`) — the daily-driver workspace for the five
   membership roles (`owner`, `dispatcher`, `agent`, `crew`, `readonly`)
   and platform staff (`support`, `ops_admin`). Dense, keyboard-friendly,
   data-first. The boarding scanner inside it is an offline-first PWA —
   jetties have bad signal.

## Design principles

- **Operations first, decoration second.** A dispatcher should read trip
  state at a glance from 3 meters away; an agent should sell a ticket with
  zero typing where possible.
- **Status is color.** Every domain state (trip lifecycle, payment,
  checklist, alert severity) has a fixed token — never improvised.
- **Time is the axis.** Schedules, departures, alerts — the UI is
  chronological. Tabular digits for all times and amounts.
- **Offline is a feature, not an error.** The boarding surface works with
  zero connectivity; the rest of the portal degrades to read-only with a
  visible badge, never a white screen.
- **Empty states teach.** Every empty list explains *how to create the
  first thing* with a direct action.
- **Verify before money.** Any irreversible money action (refund,
  till close, booking confirm) shows a summary card before commit;
  sensitive actions go through the sudo re-auth gate the backend enforces.

## Docs index

| File | Contents |
|---|---|
| [01-stack-and-foundation.md](01-stack-and-foundation.md) | Toolchain, libraries, folder structure, quality gates |
| [02-design-system.md](02-design-system.md) | Tokens: palette, type, spacing, elevation, motion, dark mode |
| [03-iconography-and-imagery.md](03-iconography-and-imagery.md) | Icon map (lucide), imagery direction, asset inventory |
| [04-information-architecture.md](04-information-architecture.md) | Personas, sitemap, nav shells, role → page matrix |
| [05-public-site.md](05-public-site.md) | Every public page, granular spec |
| [PUBLIC-PAGES.md](PUBLIC-PAGES.md) | Flat inventory of all 23 public URLs + per-page energy/motion budget |
| [PORTAL-PAGES.md](PORTAL-PAGES.md) | Flat inventory of all 33 /app routes + role access + energy budgets |
| [ROLE-VIEWS.md](ROLE-VIEWS.md) | Per-role rendered experience � nav, pages, controls, a day in the life |
| [06-portal-shell-and-dashboards.md](06-portal-shell-and-dashboards.md) | Portal chrome + per-role dashboards |
| [07-operations-pages.md](07-operations-pages.md) | Trips, dispatch board, monitoring, incidents, notices |
| [08-registry-pages.md](08-registry-pages.md) | Fleet, crew, network, safety, devices, settings |
| [09-money-flows.md](09-money-flows.md) | Guest checkout, agent POS, tills, refunds, reports |
| [10-boarding-pwa.md](10-boarding-pwa.md) | Offline-first scanner — the flagship surface |
| [11-components.md](11-components.md) | Full component inventory with props/variants/states |
| [12-build-phases.md](12-build-phases.md) | Build order + per-phase acceptance criteria |
