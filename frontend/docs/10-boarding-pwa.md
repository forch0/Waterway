# 10 — Boarding PWA (flagship)

`/app/boarding/<trip_id>` — the screen that makes the portfolio. A
phone-first QR scanner that keeps working when the jetty's signal dies.
This page is **installed to home screen** (PWA) and is the only
fully-offline surface; the rest of the portal degrades to read-only.

## The contract with the backend

- Manifest pull: `GET …/trips/<id>/manifest/download` → checksummed
  roster payload → cached in IndexedDB, checksum verified client-side
  (mirrors backend verify logic)
- Boarding push: `POST /api/v1/offline/events` batch of
  `{ticket_ref, trip_id, boarded_at, device_event_id}` — backend
  dedupes on `device_event_id` AND on already-boarded tickets
- Ticket payloads are HMAC-signed — **verified client-side before the
  API call** (invalid QR rejected instantly, even offline)
- Revocation feed: device-scoped manifest revocations polled on sync —
  stale manifest → warn + force re-pull

## UX — the scan loop

```
┌─────────────────────────────┐
│ Trip: Lekki→Ikoyi 09:30     │  status + sold/cap
│ ● synced · manifest v2      │  conn badge + version
│ ┌─────────────────────────┐ │
│ │    camera viewfinder    │ │  full-width, torch + flip
│ │   (scan region guide)   │ │
│ └─────────────────────────┘ │
│ last scan: bkg_8x… Amara O. │
│ queued: 3 ▸ syncing…        │
└─────────────────────────────┘
```

Per scan:

1. Decode → **verify HMAC locally** (key per trip/device scope —
   fetched at manifest pull) — fail → red flash + "Invalid ticket"
   + buzz; no network needed
2. Match against cached manifest — unknown ticket → amber "Not on this
   manifest" (still queued for server adjudication)
3. Online → immediate `record_boarding`; offline → enqueue to `idb`
   outbox with `device_event_id` (UUID v4)
4. Success flash: green + `circle-check` + passenger name + seat count
   "37/120 boarded" + haptic

### Sync engine

- Outbox drains FIFO every 5s when `navigator.onLine` + on `online`
  event + on page focus; batch POST
- Server response per event: `applied` / `duplicate` / `rejected`
  (reason chip: wrong-trip, cancelled ticket) — rejected items move to
  a `Conflicts` tray for agent review; never silently dropped
- Queue badge on the conn indicator: `cloud-upload 3` amber while
  pending; `emerald ✓` when drained
- Manifest auto-refresh on `departure` transition + hourly; version
  chip shows stale state

### Failure honesty (mirrors ADR-0007)

The UI surfaces what the backend guarantees — no over-promising:

- Clock skew: `boarded_at` is device time → show server-applied time in
  results, label "device clock" on queued rows
- Revoked manifests can't reach an offline device → "last synced
  hh:mm" always visible, stale >2h → amber warning "manifest may be
  outdated — board at captain's discretion" (operational reality)
- Two scanners boarding the same ticket: second gets `duplicate` —
  shown as info, not error

## Sub-views

- **Roster tab**: manifest as searchable list — name, ref, ticket type,
  `boarded` check toggle-able to manual check-in (gloves/no camera flow)
  with same dedupe semantics
- **Summary tab**: boarded vs sold, per-type counts, unboarded list
  ("no-shows at T-10min"), `Finalize` nudge near departure

## Install & device model

- `manifest.webmanifest`: standalone, brand icon, `Boarding` name
- Device registration: `Register this device` from the scanner setup —
  creates `SyncDevice` (name = device guess, editable) — required
  before first manifest pull; revoked devices get hard-blocked with a
  clear screen ("device revoked — contact dispatcher")
- Service worker scope: precaches scanner shell + ticket-verify code;
  runtime-caches only the manifest endpoints (stale-while-revalidate)

## Demo/QA hooks

- "Demo scan" button in dev: renders sample QR tiles from the seeded
  booking to screen-scan against
- Playwright e2e: fake camera → decode → offline toggle → queue →
  reconnect → verify `applied` + conflict row rendering
