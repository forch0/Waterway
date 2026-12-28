# 06 — Portal Shell & Dashboards

Dense instrument panel. Light default, dark available. Keyboard-complete:
`⌘K` command palette, `/` focuses search, `g then <key>` nav chords
(`g b` board, `g t` trips, `g s` scan, `g m` money).

## AppShell

```
┌────────────────────────────────────────────────────────┐
│ TopBar  (h-12, border-b)                               │
│  logo · operator-switcher · ⌘K search · conn badge ·   │
│  notif tray · user menu                                │
├──────────┬─────────────────────────────────────────────┤
│ Sidebar  │  Page content                               │
│ (w-56,   │  ┌─ PageHeader: title, subtitle, actions ─┐ │
│ collap-  │  │ Filters/context bar per page           │ │
│ sible    │  ├────────────────────────────────────────┤ │
│ to 64px) │  │ …                                      │ │
└──────────┴─────────────────────────────────────────────┘
```

- **Sidebar**: grouped nav (per IA), active item `--brand` accent bar +
  tint; collapsed = icon-only + tooltips; `Monitoring` and `Refunds`
  carry count badges (open alerts, pending refunds); bottom: operator
  logo block + version
- **TopBar**: operator switcher (multi-membership), ⌘K, connectivity
  badge (`wifi`/`wifi-off` — drives read-only degrade), notification
  tray (unread dot → drawer), user menu (profile, density toggle,
  theme, `lock-keyhole` "sudo session" indicator, logout)
- **Notification tray drawer**: recent `Notification` rows — template
  icon, subject, time-ago, channel+status chips
- **Sudo gate**: when backend 403s `sudo_required` → modal: lock icon,
  password field, "confirm to continue" — reissues the action on success

## `/app/dashboard` — role-adaptive

### Owner

- KPI cards ×4: *today's revenue* (₦, sparkline 7d) · *bookings today*
  · *seats filled* (sold/capacity %, radial) · *open alerts*
- `LiveBoard` strip: today's trips as horizontal timeline chips
  (status-colored, click → trip)
- Revenue trend (Recharts area, 30d) + bookings by channel (donut:
  online/counter)
- Pending queue card: unacknowledged alerts, pending refunds,
  expired-soon crew credentials, expiring documents
- Quick actions: `+ Trip` `+ Booking` `+ Notice` `+ Member`

### Dispatcher

- `LiveBoard` dominates: every live trip card — status badge, times,
  sold/capacity bar, readiness dots (crew · checklist · vessel · holds),
  transition CTA inline (contextual: "Open boarding"/"Depart"/"Arrive")
- Alerts queue (open first, ack action inline)
- "Needs attention": trips missing captain, failed checklists, open
  holds, vessels with open critical defects
- Weather/notices strip

### Agent

- Till status card first: open session? `Open till` CTA else
  session summary (float, sales count, cash expected)
- Next sailings *at my terminal* (TerminalAssignment-scoped) with
  `Sell` + `Scan` quick links
- My sales today: count + ₦ + last transactions
- Scan queue shortcut → boarding surface

### Crew

- Phone-first single column: my assignments (upcoming trips, role,
  sms code chip), current trip card with **Check in** / **Check out**
  big buttons, my trip's manifest (roster view), my credentials status

### Readonly

- Owner layout minus all actions — pure KPIs, live board, reports links

### Platform staff (`support`/`ops_admin`)

- Operators table: name, status, members, trips-30d, `Activate/
  Suspend/Verify` actions; platform KPIs (operators live, bookings
  today system-wide); platform users admin; links to Django admin

## Empty states

Every dashboard card degrades to an instructive empty ("No trips today
— generate from a schedule" → deep link). Never a blank panel.

## Realtime

Polling-first (15s board, 30s dashboards — matches metrics cadence);
`focus`/`online` triggers refetch. Future: SSE/WebSocket for board.
