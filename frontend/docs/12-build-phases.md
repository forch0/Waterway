# 12 — Build Phases

Ordered so every phase ends in a *usable* surface against the real API
(`:8001`). Each phase: scope → acceptance criteria. Commit per phase.

## F1 — Foundation

Vite+TS scaffold, Tailwind v4 + tokens, eslint/prettier, router +
query + api client (envelope, ApiError), `ui/` primitives, AppShell +
PublicHeader skeletons, MSW + vitest + playwright harness, CI job.

*Done when:* `npm run dev` shows themed shells; `npm run lint`, `tsc`,
`vitest`, playwright smoke all green in CI.

## F2 — Public storefront

Landing + search card, `/o/<slug>` storefront, results, sailing detail,
notices page, terminals map, legal/about/help. White-label engine
(branding → CSS vars). Zero auth — pure public API.

*Done when:* seeded Lagoonline renders end-to-end; a search → sailing
flow works against the real API; axe clean.

## F3 — Guest booking funnel

Checkout → sandbox payment → confirmation + QR tickets → lookup page.
Idempotent submit, payment state machine, capacity-error handling.

*Done when:* Playwright e2e books a seat against the live API and the
ticket QR verifies with the backend's own payload check.

## F4 — Auth + portal shell

Login, MFA challenge, invite accept, sudo gate modal, AppShell +
sidebar + topbar, role-filtered nav, 403 route guard, operator
switcher, dark mode, density toggle.

*Done when:* all 5 seeded roles log in and see correctly-scoped nav.

## F5 — Operations core

Dashboard (owner+dispatcher variants), dispatch board, trip list +
detail (readiness, transitions, crew assign, roster, manifests tab),
monitoring queue, manifests pages.

*Done when:* a dispatcher runs a full day against seed data —
boards → departs → arrives → closes a trip entirely in UI.

## F6 — Money surfaces

POS (cash + online), tills (open/close/closeout), bookings list +
detail, refund sheet + queue, reports (sales/recon/closeouts/occupancy).

*Done when:* an agent opens a till, sells, closes — and the variance
matches the seeded closeout flow; a refund goes through sudo.

## F7 — Boarding PWA

Scanner (decode → local HMAC verify → queue/apply), idb manifest cache,
outbox + conflicts tray, roster manual check-in, device registration,
service worker + installable manifest, offline banners.

*Done when:* with network killed, 5 scanned tickets queue, then apply
on reconnect — e2e proves it; revoked device is hard-blocked.

## F8 — Registry + admin

Vessels, crew + credentials, network (terminals/routes/schedules +
generate-trips/fares), safety templates/runs/holds, devices admin,
incidents, notices composer, notifications log, audit, settings
(profile/branding/members/contacts/documents/templates).

*Done when:* an owner configures branding and sees it live on the
storefront; onboarding checklist → active operator is fully UI-driven.

## F9 — Polish & portfolio finish

Storybook, motion passes, empty-state art, keyboard chords, perf
budgets (Lighthouse ≥90), crew phone surface, platform staff views,
README + demo gif.

*Done when:* a 2-minute screen recording shows the full journey:
book → pay → dispatch → scan offline → sync → closeout.
