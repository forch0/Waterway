# Portal Pages — Complete Inventory

Every URL inside `/app` — the operator workspace. Auth-gated; role
column shows minimum access (r = read, w = write). Energy scale same
as public: **◦ still** / **◦◦ tactile** / **◦◦◦ cinematic**.

Portal motion philosophy: *speed over spectacle.* Reveals are instant-
ish (120–200ms), nothing parallaxes, the only animation that matters is
**state changing** — a trip transitioning, a scan landing, a till
closing. The two ◦◦◦ pages are the scanner and the dispatch board —
the surfaces a screen recording will show off.

---

## TODAY

### 1 · `/app/dashboard` — Role-adaptive home ◦◦
owner/dispatcher/agent/crew/readonly/platform — all `r`
**Sections (owner):** KPI strip (today's ₦, bookings, fill %, open
alerts) → live-board chips → revenue trend + channel donut → pending
queue (alerts, refunds, expiring credentials) → quick actions.
**Variants:** dispatcher = LiveBoard dominant + needs-attention;
agent = till status + my-terminal sailings + my sales; crew = phone
single-column (assignments, check-in buttons, manifest); readonly =
owner minus actions; platform = operator table + system KPIs.
**Motion:** KPI count-up on load, live chips status-pulse.

### 2 · `/app/board` — Dispatch board ◦◦◦
owner/dispatcher `w`, agent `r`
**Sections:** date head + refresh countdown → filter rail
(status/route/needs-attention) → trip card grid (or timeline toggle):
route+times, status italic, sold/cap hairline, readiness dot-strip
(crew·checklist·vessel·holds), contextual transition CTA, alert chip.
**Motion:** status transitions animate in place (card doesn't reload —
badge morphs, CTA swaps); overdue card breathes red border; "needs
attention" filter slides cards out.
**States:** wall-display mode (density compact, chrome off, `?wall=1`).

### 3 · `/app/boarding/<trip>` — Scanner (PWA) ◦◦◦
owner/dispatcher/agent
**The flagship.** Full spec in `10-boarding-pwa.md`. Camera viewport,
last-scan strip, queue badge, roster + summary tabs, offline queue +
conflicts tray, device registration, install-to-home-screen.
**Motion:** scan feedback = full-viewport color flash (green/amber/red)
+ passenger name slide — designed for peripheral vision while scanning.

## OPERATIONS

### 4 · `/app/trips` — Trip list ◦
DataTable: status, date/time, route, vessel, captain, sold/cap,
boarded. Filters: status multi, route, vessel, date range.

### 5 · `/app/trips/new` — Create ◦
Form: route, vessel (conflict-surfaced), date, dep time — exclusion
error maps to vessel field.

### 6 · `/app/trips/<id>` — Trip detail ◦◦
**Sections:** status timeline header (scheduled→…→closed) → readiness
panel (until departed: captain · checklist · defects · holds, each
with fix-link) → action bar per state → tabs: *Passengers* · *Roster*
(crew assign panel: eligibility dots, captain flag) · *Checklist* ·
*Manifests* (versions, checksum, revoke) · *Holds* · *Check-ins*
(timeline) · *Activity* (audit).
**Motion:** timeline steps fill as transitions land.
**States:** cancel dialog with affected-bookings warning.

### 7 · `/app/bookings` — Booking list ◦
ref chip, passenger, trip, channel icon, amount mono, payment status,
booking status. Filters + search by ref/name.

### 8 · `/app/bookings/<id>` — Booking detail ◦
Summary card (tickets w/ status + QR links) → payment timeline → audit
refs → actions: cancel, refund sheet, resend notification.

### 9 · `/app/manifests` + `/app/manifests/<id>` ◦
List: version, trip, checksum, current/revoked. Detail: roster table,
status counts, checksum-verify indicator, download/print, revoked
banner → successor link.

### 10 · `/app/monitoring` — Overdue + check-ins ◦◦
**Sections:** alert queue (severity, trip, last-check-in delta ticking
live, ack inline) → check-in map (MapLibre: terminal pins + last-known
positions, freshness-colored) → live-trips strip.
**Motion:** alert delta counts live; map markers drift to latest.

### 11 · `/app/incidents` + `/<id>` + `/new` ◦
List (severity/status/category, filters) → detail (linked trip,
evidence, transitions, resolution note, audit line) → report form —
reachable by *all* roles incl. crew.

### 12 · `/app/notices` + `/new` + `/<id>` ◦
List (scope chips, window, draft/active/expired) → composer: fields +
**live preview rendered as the public ribbon** → publish/expire.

## MONEY

### 13 · `/app/pos` — Walk-up sale ◦◦
agent+ — keyboard-first, zero scroll.
Two-pane: sailing chips (my terminal, scheduled/boarding) → cart
(type rows, names optional, cash|online channel, tendered→change,
total mono-large) → receipt panel (ref + QR tiles, print) → reset.
Idempotent cart key. **States:** offline = sale blocked w/ clear
message (only *scans* queue offline, never sales).

### 14 · `/app/money/tills` — Cash sessions ◦
My-session card (float, expected, sales count, open/close) →
`CloseoutSheet` (expected vs declared, variance color-coded, print) →
sessions table (staff view).

### 15 · `/app/money/refunds` — Refund queue ◦
Pending first, approve inline (sudo), settled history; filters.

### 16 · `/app/money/reports` — Reporting ◦
Tabs: **Sales** (date-range, group-by, bar+table, CSV) ·
**Reconciliation** (per-day expected-vs-declared, variance column,
drill to session) · **Trip closeouts** · **Occupancy** (sold/cap
trend). URL-state filters, CSV export, print.

## FLEET & NETWORK

### 17 · `/app/vessels` + `/<id>` + `/new` ◦
Cards grid (photo slot, type chip, capacity, defect badge) → detail:
specs, **documents** (expiry badges, upload), **defects** (report/
resolve), upcoming trips.

### 18 · `/app/crew` + `/<id>` + `/new` ◦
Table (role chips, credential dot, next assignment, linked-user) →
detail: profile, credentials (verify, expiry), assignment history,
linked user picker.

### 19 · `/app/network/terminals` + `/<id>` ◦
Map + table → detail: map, routes-through, assigned agents.

### 20 · `/app/network/routes` + `/<id>` + `/new` ◦
Table → map preview of leg → endpoint pickers (unique-endpoints error
inline).

### 21 · `/app/network/schedules` + `/<id>` + `/new` ◦
Table (route, dep HH:MM, SMTWTFS chips, window) → detail + exceptions
tab → **`Generate trips`**: range → preview count → run → result toast.

### 22 · `/app/network/fares` + `/new` ◦
Table (route, pax type, ₦, validity, priority) → form w/ validity
pickers.

## SAFETY & SYNC

### 23 · `/app/safety/templates` + `/<id>` ◦
List → item editor: ordered rows, drag reorder, per-item critical
toggle, activate switch.

### 24 · `/app/safety/runs` + `/<id>` ◦
List (trip, starter, completed, pass/fail) → per-item results,
failed red.

### 25 · `/app/safety/holds` ◦
Open holds table → release w/ resolution note.

### 26 · `/app/devices` — Sync devices ◦
Name, platform, last_seen, active/revoked, sync stats; register +
revoke (confirm).

### 27 · `/app/notifications` — Delivery log ◦
Template chip, channel icon, status, masked recipient → drawer: body,
attempts timeline, error text.

### 28 · `/app/audit` — Audit log ◦
Append-only stream — time, actor, action chip, entity ref, IP; filters.
Read-only by design (no edit affordances anywhere).

## ADMIN

### 29 · `/app/settings/*` — owner only ◦
6 sub-pages: **Profile** · **Branding** (logo/favicon, color pickers,
**live storefront preview card** — the money shot) · **Documents** ·
**Escalation contacts** · **Members** (invite, role, suspend,
terminal assignments) · **Notification templates** (`{{var}}` editors,
preview).

### 30 · `/app/platform/*` — platform staff ◦
Operators table (status lifecycle: onboarding→active→suspended,
verify/activate/suspend) → platform users admin → Django-admin deep
link.

### 31 · `/app/onboarding` — New-operator wizard ◦◦
owner of an `onboarding` operator — the activation path.
Steps (rail left, progress ring): register → branding → first
terminal → first route → first vessel → first crew → first schedule →
**go live**. Each step deep-links to its registry form; wizard tracks
completion. **Motion:** step transitions slide; final step = "your
storefront is live" moment (confetti-free — a ripple ring).

### 32 · `/app/me` — Own account ◦
Profile, password change, **MFA enroll/disable** (TOTP QR), active
sessions, sudo-status indicator.

### 33 · `/app/403` — Forbidden ◦
"Your role is *agent* — this needs dispatcher+" → home. Never a silent
redirect.

---

## Build-order notes

- **F4**: shell + 32/33 (auth, me, 403)
- **F5**: 1 (owner/dispatcher), 2, 4–6, 9, 10 → *dispatcher runs a
  whole day in UI*
- **F6**: 13–16 (+8 money actions)
- **F7**: 3 — the scanner, offline-capable
- **F8**: 7, 11–12, 17–28, 29, 30, 31
- **F9**: dashboards for agent/crew/readonly/platform (variants of 1),
  polish, wall mode

Page count: **33 portal routes**, ~9 of which are list+detail pairs.
The three ◦◦◦ surfaces — board, scanner, onboarding wizard — are the
ones that demo the product.
