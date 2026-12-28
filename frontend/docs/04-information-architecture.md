# 04 — Information Architecture

## Personas

| # | Persona | Surface | Goals | Device context |
|---|---|---|---|---|
| P1 | **Guest passenger** | public | find a sailing, pay, get a QR ticket | phone, poor signal |
| P2 | **Returning passenger** | public | look up booking, reshow QR, see notices | phone |
| P3 | **Counter agent** | portal | open till, walk-up sales, scan boarding, close till | terminal PC + phone scanner |
| P4 | **Crew member** | portal/SMS-lite | see assignments, check in on departure/arrival | feature phone → web fallback |
| P5 | **Dispatcher** | portal | run today's board, transitions, holds, incidents, overdue alerts | desktop, wallboard |
| P6 | **Operator owner** | portal | everything + settings, branding, members, reports | desktop |
| P7 | **Read-only auditor** | portal | observe, export, reconcile | desktop |
| P8 | **Platform staff** (`support`/`ops_admin`) | portal + admin | onboard operators, suspend, cross-tenant support | desktop |

## Top-level sitemap

```
/                               public — operator picker + hero + search
/o/<slug>/                      operator storefront (white-label)
/o/<slug>/search?from&to&date&pax
/o/<slug>/trip/<trip_id>        sailing detail + fare selection
/o/<slug>/checkout/<trip_id>    guest checkout (details → pay)
/o/<slug>/booking/<ref>         confirmation + tickets + QR
/booking/lookup                 ref + email → reshow tickets
/notices                        active route notices (all operators)
/about  /terminals  /help  /contact
/legal/privacy  /legal/terms
/auth/login  /auth/mfa  /auth/invite/<token>  /auth/forgot

/app                            portal (auth-required; role-scoped nav)
/app/dashboard                  role-adaptive home
/app/board                      dispatch board (today)
/app/trips  /app/trips/<id>     list + detail (state machine)
/app/bookings  /app/bookings/<id>
/app/pos                        agent walk-up sale
/app/boarding/<trip_id>         scanner (offline-capable PWA)
/app/manifests  /app/manifests/<id>
/app/monitoring                 overdue alerts + check-in map
/app/incidents  /app/incidents/<id>  /app/incidents/new
/app/notices  /app/notices/new
/app/money/tills  /app/money/refunds  /app/money/reports
/app/vessels  /app/vessels/<id> /app/crew  /app/crew/<id>
/app/network/terminals  routes  schedules  fares
/app/safety/templates  runs  holds
/app/devices
/app/audit
/app/settings/…                 profile, branding, members, contacts,
                                documents, notification templates
/app/platform                   (platform staff only) operators,
                                platform users
```

## Portal navigation (grouped, role-filtered)

```
── TODAY ────────────────────────────────
  Dashboard        layout-dashboard      all roles
  Ops board        radar                 owner dispatcher agent
  Boarding         scan-qr-code          owner dispatcher agent
── OPERATIONS ───────────────────────────
  Trips            ship                  owner dispatcher agent crew readonly
  Bookings         ticket                owner dispatcher agent readonly
  Manifests        clipboard-list        owner dispatcher agent readonly
  Monitoring       siren  (badge: open)  owner dispatcher
  Incidents        triangle-alert        owner dispatcher readonly
  Notices          megaphone             owner dispatcher readonly
── MONEY ────────────────────────────────
  Tills            calculator            owner dispatcher agent
  Refunds          rotate-ccw            owner dispatcher
  Reports          chart-column          owner dispatcher readonly
── FLEET & NETWORK ──────────────────────
  Vessels          sailboat              owner dispatcher readonly
  Crew             users-round           owner dispatcher readonly
  Terminals        anchor                owner dispatcher readonly
  Routes           route                 owner dispatcher readonly
  Schedules        calendar-clock        owner dispatcher readonly
  Fares            tag                   owner dispatcher readonly
── SAFETY & SYNC ────────────────────────
  Checklists       shield-check          owner dispatcher readonly
  Devices          tablet-smartphone     owner dispatcher
  Notifications    mail                  owner dispatcher readonly
  Audit            history               owner readonly
── ADMIN ────────────────────────────────
  Members          user-round-cog        owner
  Settings         settings-2            owner
  Platform         building-2            platform staff
```

## Role → capability matrix (UI reflects API, never the reverse)

| Capability | owner | dispatcher | agent | crew | readonly |
|---|---|---|---|---|---|
| view trips/bookings/manifests | ✓ | ✓ | ✓ | ✓(assigned) | ✓ |
| trip transitions, crew assign, holds | ✓ | ✓ | | | |
| run safety checklists | ✓ | ✓ | | | |
| sell tickets (POS), cash payments | ✓ | ✓ | ✓ | | |
| board/scan | ✓ | ✓ | ✓ | | |
| open/close own till | ✓ | ✓ | ✓ | | |
| refunds | ✓ | ✓ | | | |
| incidents: report | ✓ | ✓ | ✓ | ✓ | |
| incidents: verify/resolve, notices publish | ✓ | ✓ | | | |
| acknowledge overdue alerts | ✓ | ✓ | | | |
| registry CRUD (vessels/crew/network) | ✓ | ✓ | | | |
| devices register/revoke | ✓ | ✓ | | | |
| members, branding, settings | ✓ | | | | |
| audit log view | ✓ | | | | ✓ |
| platform operators mgmt | ops_admin | | | | |

Crew surface is intentionally thin: assignments + check-in + manifest
view of own trips — no dense tables, phone-first layout.

## Route guards

- `/app/*` requires session → else `/auth/login?next=…`
- Each portal route declares `allow: Role[]`; no-access → `403` page with
  "your role is X" + link home (never a silent redirect)
- `readonly` sees read surfaces; every mutating control renders disabled
  with a `lock` tooltip "Requires dispatcher+"
- Operator switcher in top bar if user has memberships in >1 operator
  (switching reloads scope; `operator` is a URL param preserved across nav)
