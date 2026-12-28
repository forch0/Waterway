# Public Pages — Complete Inventory

Every URL a non-staff visitor can hit. For each: the job, the sections,
the *energy* (static → cinematic), and the motion moments. Energy scale:

- **◦ still** — text/table, typography does the work
- **◦◦ tactile** — hovers, reveals, micro-interactions
- **◦◦◦ cinematic** — GSAP sequences, parallax, scroll-driven scenes

Site-wide motion base: page fade/slide 250ms, staggered section reveals,
smooth-scroll anchors, hover lifts on cards, `prefers-reduced-motion`
collapse. GSAP only earns its weight on the pages marked ◦◦◦.

---

## 1 · `/` — Platform landing ◦◦◦

**Job:** hook + route to an operator.
**Sections:** black ticker strip (live sailing count) → centered
wordmark + nav → deep-water hero (procedural texture, headline
"Cross the lagoon. *Thirty-five minutes,* guaranteed seat.", top-down
vessel motif, edge metadata, dual CTA) → operator picker cards
(Lagoonline, Delta Coast) → corridor strip → footer.
**Motion:** hero text mask-reveal on load (GSAP `stagger` on lines),
vessel wake rings slowly rotating, water noise layer drifts on scroll
parallax, operator cards rise-in staggered.
**States:** single-operator region → picker collapses to direct CTA.

## 2 · `/o/<slug>` — Operator storefront ◦◦◦

**Job:** the operator's front door — trust + funnel.
**Sections:** branded hero (operator name serif, tagline, `support_email`)
→ **live departures board** (the dark editorial table — centerpiece)
→ corridor cards over lagoon map → "why sail with us" triptych
(safety-verified / pay-any-way / real-time notices) → terminals index →
footer.
**Motion:** departures rows reveal like a split-flap board (GSAP
`stagger` + slight y); corridor map pins pulse; scroll parallax on map.
**States:** suspended operator → tasteful "service paused" page.

## 3 · `/o/<slug>/search` — Results ◦◦

**Job:** pick a sailing.
**Sections:** sticky search bar (from/to/swap/date/pax) → day-stepper
pills (prev/next 7 days) → `SailingCard` list — time block, route,
vessel chip, fare ladder, seat-bar, status → sort (time|price).
**Motion:** card stagger on search submit; seat-bar width animates.
**States:** loading skeleton rows · empty "no sailings — try next day"
with day-stepper nudge · error toast.

## 4 · `/o/<slug>/trip/<id>` — Sailing detail ◦◦

**Job:** confirm intent before money.
**Sections:** route header (times mono, status italic) → fare-picker rows
(per FareRule: type, price, qty stepper, running total) → vessel card
(photo/placeholder, capacity, type) → terminal pair cards + mini
MapLibre map → safety strip ("crew completes checklist before
departure") → sticky `Continue` bar.
**Motion:** total counts up on qty change; map pins drop-in.
**States:** sold-out → bar disabled + next-sailing suggestions ·
cancelled → grayed + notice banner.

## 5 · `/o/<slug>/checkout/<trip>` — Guest checkout ◦◦

**Job:** fastest safe path to a ticket.
**Sections (stacked cards, sticky summary right):** ① lead passenger
(name/phone/email) ② tickets (per-ticket type+name, autofill "same as
lead") ③ payment channel (`Pay online` / `Pay at terminal`) →
`SummaryCard`: sailing recap, line items, total, "seats held while you
pay" lock note.
**Motion:** section accordion opens on completion; total ticks; submit
→ progress sequence (reserving → paying → issuing).
**States:** capacity race lost → banner + alternative sailings ·
payment init fail → retry step, booking kept `initiated`.

## 6 · `/o/<slug>/booking/<ref>` — Confirmation ◦◦◦

**Job:** the payoff — ticket + QR.
**Sections:** success head (`circle-check`, ref `RefChip` copy, "save
this ref") → `TicketTile` per ticket — passenger, type, **QR 256px**,
status → sailing recap + terminal map + "arrive 30 min early" →
notification sent indicators.
**Motion:** QR tiles flip-in staggered; subtle confetti? — no, a calm
water-ripple ring on the check (editorial, not party).
**States:** `initiated` → QR grayed + "awaiting payment" + pay-now ·
cancelled → voided tiles + refund status.

## 7 · `/booking/lookup` — Retrieval ◦

**Job:** reshow tickets without an account.
**Sections:** centered card — booking ref + email/phone → renders the
confirmation view read-only. **States:** not-found inline, no
enumeration.

## 8 · `/notices` — Advisories ◦

**Job:** service truth, public.
**Sections:** operator/route filter chips → `NoticeCard` list —
severity mark, title, body, affected routes, window, active/expired.
**Motion:** none needed beyond reveals.

## 9 · `/terminals` — Directory ◦◦

**Job:** where to physically be.
**Sections:** MapLibre lagoon map (terminal pins, corridor legs) +
terminal cards — name, address, coords, operators serving, photo slot.
**Motion:** pin hover → card highlight sync (map↔list binding).

## 10 · `/terminals/<code>` — Terminal detail ◦

**Job:** one jetty, everything about it.
**Sections:** photo/map header → address + coords + "get directions" →
departures from this terminal → operators serving → facilities note.

## 11 · `/timetable` — Full schedule ◦

**Job:** the complete weekly grid (printable).
**Sections:** corridor tabs → weekday grid, times mono, vessel column,
fare → print stylesheet = clean paper timetable.

## 12 · `/fares` — Fare table ◦

**Job:** price transparency.
**Sections:** per-corridor fare tables (adult/child/student, validity
windows) → "how fares work" explainer (refund rules, child age bands).

## 13 · `/safety` — Trust page ◦◦◦

**Job:** the differentiator, told properly.
**Sections:** "Every departure is verified" hero → how it works:
checklist before departure, captain requirements, seaworthiness
certificates, vessel defect tracking, overdue-alert monitoring —
presented as a **scroll-driven story** (GSAP scenes: checklist ticks
itself in, a trip timeline animates, alert → escalation diagram).
**Why cinematic:** this page *sells* the platform's rigor; it's the
portfolio-grade storytelling surface.

## 14 · `/about` — Operator/platform story ◦

**Sections:** mission, corridor map, operating stats (italic numerals),
registration/licensing block, press kit link.

## 15 · `/help` — FAQ ◦

**Sections:** search input → accordion groups (booking, boarding,
payment, refunds, offline QR, accessibility). **States:** zero-result
→ contact card.

## 16 · `/contact` — Contact ◦

**Sections:** operator `support_email` card, platform contact, terminal
addresses, response-time note. (No contact form in v1 — mailto.)

## 17 · `/legal/privacy` · `/legal/terms` ◦

**Job:** compliance. Markdown-rendered, prose column, table of
contents rail.

## 18 · `/status` — Live service board ◦◦

**Job:** "is the water running?" — public ops health.
**Sections:** all-operator departures today (compact dark board) +
active advisories + last-updated timestamp. Public-safe fields only.

## 19 · `/auth/login` ◦

**Sections:** centered card on deep-water background — email+password,
remember, forgot link → `mfa_required` → `/auth/mfa`. Generic errors.

## 20 · `/auth/mfa` ◦

**Sections:** 6-digit OTP inputs (auto-advance), `shield` mark,
"check your authenticator" hint, device-trust checkbox.

## 21 · `/auth/forgot` + `/auth/reset/<token>` ◦

**Sections:** email → generic confirmation; reset → new password with
strength meter.

## 22 · `/auth/invite/<token>` ◦

**Job:** staff invitation acceptance (public-reachable).
**Sections:** welcome card (operator name, role), set password →
MFA enroll prompt (required for owner/dispatcher) → into portal.

## 23 · Errors: `/404` `/403` `/offline` `/503` ◦

**404** — calm flat-water illustration, "this stretch is uncharted" +
search. **403** — "this area is crew-only" + sign-in. **offline** —
PWA fallback: "no signal — your saved tickets still work" + retry.
**503** — maintenance note + expected return.

---

## Build-order notes

- **F2** ships 1, 2, 8, 9, 11, 14–17 (read-only surface)
- **F3** ships the funnel: 3, 4, 5, 6, 7
- Auth pages (19–22) land with **F4**; `/safety` + `/status` are
  polish-phase (F9) since they're storytelling, not transaction
- GSAP budget: exactly three ◦◦◦ pages — landing, storefront,
  safety — everything else is typography + restraint. That's the
  discipline that keeps it looking expensive.
