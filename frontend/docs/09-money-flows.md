# 09 — Money Flows

Three surfaces: guest checkout (public, see 05), agent POS, and the
back-office till/refund/reporting surfaces. Money is always `kobo` ints
rendered via `<MoneyText>` — `₦12,500.00`, mono, tabular.

## `/app/pos` — Agent walk-up sale

Optimized for speed at a counter — keyboard-first, no scrolling.

```
┌─ Sailing picker ────────────┬─ Cart ───────────────────────────┐
│ today's trips at MY         │ passenger type rows (qty ±)      │
│ terminal (chips, sold/cap)  │ names (optional, lead auto-fill) │
│                             │ channel: cash | online           │
│                             │ total (large, mono)              │
│                             │ [Sell & print]  [Sell]           │
└─────────────────────────────┴──────────────────────────────────┘
```

- Agent's terminal pre-filters sailings (TerminalAssignment); trips in
  `scheduled`/`boarding` only; sold-out → disabled + `sold out` chip
- `cash` channel → settle inline (amount tendered → change shown,
  `calculator` visual); `online` → provider init → QR/redirect panel
- Idempotency: cart gets a UUID key; double-click safe
- Success → compact receipt panel: ref chip, per-ticket QR (print
  layout), "New sale" reset; offline → queued sale warning (if backend
  rejects when offline, sale blocked with clear message — sales are
  never client-queued; only boarding scans are)

## `/app/money/tills` — Cash sessions

- My session card (agents): float, expected cash (computed), sales
  count, `Open till` (opening float input) / `Close till`
- Close flow → `CloseoutSheet`: expected vs declared drawer count,
  auto variance (`emerald` zero, `amber` small, `red` large), note
  field, transaction list for the session, print
- Sessions table (dispatcher/owner): agent, opened/closed, expected,
  declared, variance, status

## `/app/bookings` + detail

- Table: ref chip, passenger, trip (route+time), channel icon
  (globe/counter), amount, payment status, booking status, created
- Detail: summary card (tickets list w/ status+QR links, payment
  timeline — initiated/settled/refunded events, audit refs)
- Actions per state: `Cancel booking` (dialog: seat release + ticket
  void warning), `Refund` → refund sheet, `Resend notification`

### Refund sheet

Line-item picker (whole booking or per-payment), amount (defaults
full, editable down), reason; submit → `Refund` record (status
pending→approved→settled by webhook); status chip + timeline. Sudo
gate applies (backend enforces).

## `/app/money/refunds`

Queue view: pending approvals first, then settled history; filter by
trip/date/agent; approve (sudo) inline.

## `/app/money/reports` — Reporting

Tabbed report surface:

- **Sales**: date-range, group-by (day/route/agent/channel), bar +
  table, CSV export; totals footer (gross, refunds, net)
- **Reconciliation**: per-day expected-vs-declared across sessions —
  variance column color-coded, drill to session
- **Trip closeouts**: per closed trip — expected, collected, boarded
  count, variance, closeout record link
- **Occupancy**: sold/capacity trend by route/day (line chart)

All reports: URL-state filters (shareable links), `download` CSV,
`printer` print styles.

## Guest checkout payment states (public recap)

- `initiated` → pay-now panel stays open, timer note ("held 15 min")
- `settled` → QR tickets unlock (pending → QR grayed + "awaiting
  payment" before settlement)
- `failed`/`abandoned` → retry CTA
- refund → status line + expected timing copy
