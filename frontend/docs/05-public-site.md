# 05 — Public Site

Bright, editorial, mobile-first. Fonts: Sora display + Inter body.
Primary job: **search → pick a sailing → pay → QR ticket**, in under
2 minutes on a weak connection. Every page lists states:
`loading · empty · error · offline`.

## Global chrome

- **Header** (sticky, h-16): brand logo (Waterway on `/`, operator logo
  on `/o/<slug>`), nav — *Book · My booking · Notices · Help* —
  `Sign in` (ghost) + `Book a seat` (primary) on `/`
- **Notice ribbon** (dismissible, only when active notices exist):
  `megaphone` + text + link → `/notices`
- **Footer**: operator contact (`support_email`), terminals list, legal
  links, "Powered by Waterway" wordmark
- **Page transitions**: 200ms fade; skeletons everywhere, no spinners
  except inline form submits

## Pages

### `/` — Landing / operator picker

- Hero: full-bleed photo, headline "The water is the road.", search card
  overlapping bottom edge
- **Search card** (the funnel entry, also standalone component):
  `from` select, `swap-horizontal` icon, `to` select, date picker
  (defaults today), passenger stepper (adult/child), CTA `Find boats`
- Operator picker: when multiple operators serve a corridor — cards with
  logo, name, corridors count → `/o/<slug>`
- Value props ×3 (safety verified, pay any way, real-time notices)
- "Today's corridors" strip: route chips with next-departure time
- Trust strip + footer

### `/o/<slug>` — Operator storefront

White-label applied (brand color → `--brand-*`, logo, `support_email`).

- Hero card: operator name + tagline + `See departures`
- **Departures board** — today's trips: route, times, status badge,
  seats-left indicator ("3 left" red when <10%), `Book` CTA per row.
  Live-ish (30s refetch)
- Routes list with per-route card: endpoints, duration, fare range,
  `map-pin` terminal names
- Active notices for this operator
- About panel: registration no., contact

### `/o/<slug>/search?from&to&date&pax` — Results

- Sticky filter bar: same fields as hero card (editable inline), day
  steppers `chevron-left/right` ("Thu 12" pills)
- Result rows → `SailingCard`: departure–arrival times (mono), route
  name, vessel name + type chip, duration, fare ladder (adult/child/
  student), seats-left bar, status
- Sort: time | price. Empty: "No sailings — try next day" + day-stepper
- Selecting → sailing detail

### `/o/<slug>/trip/<trip_id>` — Sailing detail

- Route header (from → to, date, time block, status)
- Fare picker: rows per `FareRule` (passenger type, price, per-ticket
  qty stepper) → running total (mono ₦)
- Vessel card: name, type, capacity, photo/placeholder
- Terminal cards: both ends, `map-pin` → MapLibre mini-map + address
- Safety note strip ("crew verify safety checklist before departure")
- CTA → checkout

### `/o/<slug>/checkout/<trip_id>` — Guest checkout

Single page, three stacked cards (mobile one column, desktop 2-col with
sticky summary):

1. **Lead passenger** — name, phone, email (optional flag)
2. **Tickets** — per-ticket: type + name (auto-fill "same as lead"),
   price locked per fare rule
3. **Payment** — method radios: `Pay online` (sandbox provider) /
   `Pay at terminal` (cash later) — drives `channel`

Sticky summary card: sailing recap, line items, total, `lock` note
"seats held while you pay". On submit → `POST /api/v1/public/bookings`
(idempotency key = cart UUID) → confirm page.

States: seat-capacity error → inline banner + "sold out? next sailing"
CTA; payment init failure → retryable step, booking kept `initiated`.

### `/o/<slug>/booking/<ref>` — Confirmation

- Success header `circle-check` + ref (`RefChip`, copy) + "save this ref"
- Per-ticket `TicketTile`: passenger, type, QR (`qrcode.react` 256px),
  ref, status — `add to wallet`/print
- Sailing recap + terminal map + boarding note ("arrive 30 min early")
- Payment pending state → `initiated` banner + pay-now retry
- SMS/email sent indicator (`mail`/`message` icon ticks)

### `/booking/lookup` — Self-service

Form: booking ref + email/phone → `GET /api/v1/public/bookings/<ref>`
→ renders the confirmation view (read-only; refund requests via
support contact, not self-serve in v1)

### `/notices` — Route notices

Filter chips by operator/route; `NoticeCard`: severity icon, title,
body, affected routes chips, `active_from–until`, expired dimmed

### `/terminals` `/about` `/help` `/contact` `/legal/*`

- `/terminals`: all terminals, MapLibre map + cards (address, coords,
  operators serving)
- `/help`: FAQ accordion (booking, boarding, refunds, offline QR)
- `/contact`: operator support email + platform contact
- legal: markdown-rendered

### `/auth/*`

- `/auth/login`: email+password → session; on `mfa_required` →
  `/auth/mfa` (6-digit code input, `shield` art). Errors inline, no
  enumeration ("invalid credentials")
- `/auth/invite/<token>`: accept → set password → optional MFA enroll
  (owners: mandatory, enforced by backend sudo gate anyway)
- `/auth/forgot`: request → "if the email exists…" — generic response

### Error pages

`404` (calm-water illustration), `403`, offline fallback page (PWA),
maintenance page (503).

## Performance budget

LCP < 2.5s on 3G-fast; hero image `priority`+AVIF; storefront shell
< 60KB gz JS (portal chunks lazy); fonts `display=swap`.
