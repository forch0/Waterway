# 08 — Registry Pages

Configuration surfaces — lists + detail drawers + create/edit forms.
Shared pattern: `DataTable` + `FilterBar` + `EntityDrawer` (right-slide
for detail/edit) + `ConfirmDialog` for destructive ops.

## `/app/vessels` + `/app/vessels/<id>`

- Cards grid (not table — vessels benefit from visuals): photo/
  placeholder, name, `type` chip, capacity, `active` toggle state,
  open-defect count badge (critical = red)
- Detail: overview (specs, capacity, home terminal), **documents**
  (seaworthiness certs — type, expiry with `expired`/`expiring-30d`
  badges, upload), **defects** list (severity, status, description,
  reported_by/at; `Report defect` + `Resolve`), **upcoming trips**
- Form: name, reg no, type (refdata), capacity, notes

## `/app/crew` + `/app/crew/<id>`

- Table: name, role(s) chips, credential status dot, next assignment,
  linked-user indicator, active
- Detail: profile, **credentials** (type, number, expiry, `verified`
  badge — verify action uploads doc), assignment history, linked user
  account picker
- Form + credential sub-forms; "linked user" explainer (crew can log in
  to check in)

## `/app/network/*` — Terminals · Routes · Schedules · Fares

- **Terminals**: map + table (name, code, coords, active);
  detail: map, address, routes through it, assigned agents
  (TerminalAssignment list)
- **Routes**: table (from→to names, distance, est. duration, active);
  map preview drawing the leg; endpoint pickers enforce the
  unique-endpoints rule (error surfaces inline)
- **Schedules**: table (route, `HH:MM` dep, weekday chip row
  `S M T W T F S`, valid window); detail + exceptions tab
  (date + note, unique-date enforced); **`Generate trips`** action:
  date-range picker → preview count → run → "created 10 trips"
- **Fares**: table (route, passenger type, price ₦, currency, validity,
  priority); form with validity pickers + priority explainer

## `/app/safety/*` — Checklists

- **Templates** list: name, items count, active; detail = item editor —
  ordered list, `grip-vertical` reorder, per-item `critical` toggle +
  label; activation toggle
- **Runs**: list (trip, started_by, completed, result pass/fail);
  detail = per-item result rows (pass/fail + note), failed items red
- **Holds**: open holds table (trip, checklist, reason, raised_at,
  raised_by, `Release` with resolution note)

## `/app/devices` — Offline sync devices

Table: name, public ref, platform, last_seen, `active`/`revoked`.
Actions: `Register` (name+platform) and `Revoke` (confirm). Rows show
sync stats (events pushed, last manifest pull). Revoked → red badge +
"device can no longer pull manifests" tooltip.

## `/app/notifications` — Delivery log

Table: created, template code chip, channel (sms/email icon), status,
recipient masked, subject preview; detail drawer: full body, delivery
attempts timeline, error text if failed.

## `/app/audit` — Audit log

Append-only stream: time (mono), actor, action chip, entity type+ref,
IP; filters: actor, action, entity, date range. Read-only everywhere —
the UI itself signals "no edit affordances exist".

## `/app/settings/*` (owner only)

- **Profile**: operator name, slug (readonly), registration no.,
  contact email/phone, timezone
- **Branding**: logo + favicon upload, `primary_color`/`secondary_color`
  pickers with live storefront preview card (renders the public search
  card in-brand), contrast check indicator
- **Documents**: operator docs register (like vessel docs)
- **Escalation contacts**: ordered list (name, role, phone, email) —
  used by overdue-alert escalation
- **Members**: table (user, role, status, terminal assignments);
  `Invite` (email+role → invitation link), change role, suspend/
  reactivate, terminal assignment multi-select for agents
- **Notification templates**: template code → subject/body editors with
  `{{var}}` tokens documented, channel toggle, preview with sample data

## `/app/platform/*` (platform staff)

- Operators table: name, slug, status, members count, bookings-30d;
  actions `verify`/`activate`/`suspend` — status lifecycle chips
  (`onboarding→active→suspended`)
- Platform users table + role assignment (support/ops_admin)
- Deep link to `/admin/` for model-level work
