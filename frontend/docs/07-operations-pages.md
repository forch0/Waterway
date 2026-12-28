# 07 — Operations Pages

The dispatcher's day: board → trips → boarding → monitoring → incidents.

## `/app/board` — Dispatch board (today)

The signature ops screen — designed to run on a wall-mounted display.

- Date header (default today, `calendar-days` pick) + refresh countdown
- **Trip cards** (grid 2–3 col, or timeline view toggle) — per trip:
  - route + times (dep mono, est-arrival), status badge (pulsing when
    `boarding`), vessel name
  - capacity bar `sold/capacity`, boards count
  - readiness dots row: `crew`(captain assigned) · `checklist`(passed) ·
    `vessel`(no critical defects) · `holds`(none) — each hover → detail
  - inline transition button — only the *valid next actions*:
    `Open boarding` → `Depart` → `Arrive` → `Close`, or `Cancel`
  - alert chip if an OverdueAlert is open on it
- Filter chips: status · route · "needs attention" preset
- Transition clicks → `ConfirmDialog` with the consequence summary
  (e.g., "Depart locks the manifest at N boarded / M sold")

## `/app/trips` — Trip list

`DataTable`: status badge · date/time · route · vessel · captain ·
sold/cap · boarded · actions. Filters: status multi-select, route, date
range, vessel. Row → detail. `+ New trip` (form: route, vessel, date,
departure_time; server validates the vessel-window exclusion → error
maps to vessel field "already booked on this window").

## `/app/trips/<id>` — Trip detail (the ops core)

- Header: status timeline (`scheduled→boarding→departed→arrived→closed`,
  done/current/next states), route, date, vessel card link
- **Readiness panel** (until departed): checks list — captain assigned,
  checklist passed, no critical defects, no open holds — green/red,
  each with fix-link ("assign crew →")
- **Tabs**: `Passengers` (sold tickets, boarded state per ticket),
  `Roster` (crew assignments + check-ins), `Checklist` (latest run
  results), `Manifests` (versions + checksum + download + revoke),
  `Holds`, `Check-ins` (timeline), `Activity` (audit trail of this trip)
- Action bar per state (mirrors board logic + `Regenerate manifest`)
- Cancel → dialog with reason field + "N confirmed bookings affected,
  refund policy" warning

### Crew assignment sub-panel

Eligible crew rows (role chips, credential validity dot, conflicts
grayed) → assign with role + optional override note; captain flag.

## `/app/boarding/<trip_id>` — Scanner

See **[10-boarding-pwa.md](10-boarding-pwa.md)** — deserves its own doc.

## `/app/manifests`

- List: version, trip, generated_at/by, checksum short, `current` chip /
  `revoked` badge, boarding counts
- Detail: full pax+crew roster table (masked contact cols), status
  counts, checksum verify indicator, `Download JSON` + `Print` (print
  stylesheet = the operational sheet)
- Revoked → red banner + reason + link to successor

## `/app/monitoring` — Overdue & check-ins

- **Alert queue** (primary): severity, trip, last check-in delta
  ("no contact 42m"), status, `Acknowledge` inline, escalate note,
  resolved history tab
- Check-in map: MapLibre — terminal pins + last-known positions of live
  trips (check-in coords), color by freshness
- Live trips strip with stale-indicator (expected-vs-last check-in)

## `/app/incidents`

- List: severity, status, trip, category, reporter, age; filters by
  status/severity/category
- Detail: description, linked trip/terminal, evidence links, status
  transitions (`Reported→Verified→Resolved`/`Dismissed`), resolution
  note, audit line
- `Report incident` form — reachable by all roles (agents/crew too):
  category select (refdata), severity, trip picker (today's), free text,
  optional photo link

## `/app/notices`

- List: title, scope chips (routes), severity, active window,
  status (draft/active/expired), `Publish`/`Edit`/`Expire` actions
- Composer: title, body (markdown-lite), severity, route multi-select,
  `active_from`/`active_until` pickers, live preview card (renders as
  the public ribbon will)
