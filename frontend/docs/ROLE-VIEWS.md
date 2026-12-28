# Role Views — What Each Person Actually Sees

The portal renders seven distinct experiences off one codebase. This is
the authoritative per-role view: nav visible, pages reachable, controls
enabled, and what a shift looks like. Rule: **nav hides what you can't
use; controls disable with a lock tooltip when you're one level short;
direct URLs 403 with your role named.**

Role column shorthand: `w` write · `r` read · `–` hidden.

---

## 1 · OWNER — "sees everything, signs everything"

**Context:** multi-monitor desk, runs the operator.
**Nav:** every group — Today, Operations, Money, Fleet & network,
Safety & sync, Admin (Members, Settings).
**Dashboard:** KPI strip (revenue ₦ sparkline, bookings, fill %, open
alerts) + LiveBoard + revenue/channel charts + pending queue + quick
actions.
**Their day:** glance KPIs → board anomalies → refund queue approvals
→ credential-expiry nudges → reports at close of day → settings.
**Everything `w`.** Sole access to: settings pages, member invites/
suspends, audit log, branding, notification templates.

## 2 · DISPATCHER — "the day's conductor"

**Nav:** all except Admin (no Members/Settings, no Audit).
**Dashboard:** LiveBoard-dominant + needs-attention queue + alerts.
**Their day:** the board is home — open boarding, depart, arrive,
close; release holds; run checklists; acknowledge overdue alerts;
verify/resolve incidents; publish notices; assign crew; regenerate
manifests; register/revoke devices.
**Pages `w`:** board, trips, boarding, manifests, monitoring,
incidents, notices, safety (all), devices, registry (vessels/crew/
network/fares), POS+tills+refunds. **Pages `r`:** bookings, reports,
notifications log. **Hidden:** audit, members, settings, platform.

## 3 · AGENT — "till, scan, go home"

**Context:** terminal PC + phone scanner; TerminalAssignment scopes
*which* terminal they work.
**Nav (thin):** Dashboard · Ops board `r` · Boarding `w` · Trips `r` ·
Bookings `r` · Manifests `r` · POS `w` · Tills `w` · Incidents (report
only).
**Dashboard:** till status card first (open? float? sales count) →
next sailings **at my terminal** with Sell/Scan links → my sales today.
**Their day:** open till → sell walk-ups → scan boarding for departing
trips → report incidents if seen → close till → variance review.
**Hidden:** monitoring, notices, refunds, reports, fleet, safety,
devices, notifications, audit, admin. Booking detail `r` only for
their own sales; refunds visible as read-only status lines on their
bookings, never actionable.

## 4 · CREW — "phone in pocket"

**Context:** feature-phone-first crew get SMS; smartphone crew get a
*deliberately thin* portal — not the full sidebar.
**Shell:** collapses to a 3-tab layout — **Assignments · Check-in ·
Me** — no dense tables.
**Pages:** `/app/dashboard` = assignments list (trip, role, sms_code
chip) + current-trip card with big **Check in/Check out** buttons +
own-trip manifest roster + incident report button + own credentials
status.
**Hidden:** essentially everything else — board, POS, tills, registry,
settings. Trips detail `r` scoped to assigned trips only.
**Why it matters:** crew UX is judged on a 5" screen at a jetty.

## 5 · READONLY — "the auditor's eyes"

**Nav:** full mirror of owner minus Admin-write — everything visible,
nothing editable.
**Dashboard:** owner layout minus actions.
**Pages:** all lists/details `r` + audit log `r` + reports `r` — the
auditor journey: board → trip → manifest → till closeout → audit
trail, exportable.
**Every mutating control:** disabled + `lock` tooltip "Requires
dispatcher+" — the UI advertises the permission model instead of
hiding it.

## 6 · PLATFORM SUPPORT — "help desk"

**Nav:** Dashboard + Platform group only (operators, platform users)
+ read access to operator-scoped pages when impersonating for support.
**Dashboard:** operators table (status, members, trips-30d, bookings),
system KPIs, platform user admin, `/admin/` deep link.

## 7 · PLATFORM OPS_ADMIN — "runs the platform"

Same surface as support plus `w`: operator lifecycle actions
(verify → activate → suspend), platform user role assignment,
cross-tenant reads for ops oversight. Onboarding wizard monitoring.

---

## Cross-cutting rules (apply to every role)

- **Operator switcher** appears only with memberships in >1 operator;
  switching preserves the current route and re-scopes data
- **`useCan(cap)`** drives every mutating control — never hidden
  buttons that 403; `required_roles`/`read_roles` on the API is the
  source of truth, the UI mirrors it
- **Sudo gate:** owner/dispatcher mutations on money/safety surfaces
  may get `sudo_required` → global modal, then the action re-fires —
  visible as a lock pulse on the control that triggered it
- **Offline degrade:** conn badge → `wifi-off` → all pages render
  read-only from cache, mutation controls disabled with "offline"
  tooltip; the boarding surface is the lone exception (queues)
- **TerminalAssignment scoping** shows up as empty states, not hidden
  data: an agent with no assignment sees "ask your dispatcher to assign
  you a terminal" — honest, not silent

## Role × page matrix (condensed)

| Page | owner | disp | agent | crew | readonly | platform |
|---|---|---|---|---|---|---|
| dashboard | w | w | w | w(thin) | r | w |
| board | w | w | r | – | r | – |
| boarding scan | w | w | w | – | – | – |
| trips | w | w | r | own | r | r |
| bookings | w | r | own | – | r | – |
| pos / tills | w | w | w | – | – | – |
| manifests | w | w | r | own | r | – |
| monitoring | w | w | – | – | r | – |
| incidents | w | w | report | report | r | – |
| notices | w | w | – | – | r | – |
| refunds / reports | w | w | – | – | r | – |
| registry (all) | w | w | – | – | r | – |
| safety | w | w | – | – | r | – |
| devices / notifs | w | w | – | – | r | – |
| audit | w | – | – | – | r | – |
| settings / members | w | – | – | – | – | – |
| platform | – | – | – | – | – | w |
