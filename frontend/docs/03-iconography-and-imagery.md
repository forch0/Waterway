# 03 — Iconography & Imagery

One icon set, used consistently: **lucide-react** (`stroke-width: 1.75`,
20px default, 16px in tables/inputs). No emoji in UI. Below is the
canonical icon map — reuse it, don't invent new metaphors.

## Navigation & chrome

| Context | Icon | Notes |
|---|---|---|
| Dashboard / home | `layout-dashboard` | |
| Trips | `ship` | primary domain icon |
| Dispatch board | `radar` | live ops |
| Bookings / tickets | `ticket` | |
| Boarding / scanner | `scan-qr-code` | |
| Manifests | `clipboard-list` | |
| Monitoring / alerts | `siren` | open alerts; `bell` for notifications tray |
| Incidents | `triangle-alert` | |
| Notices | `megaphone` | |
| Vessels | `sailboat` | (or `ship` secondary) |
| Crew | `users-round` | |
| Safety checklists | `shield-check` | failed → `shield-x` |
| Terminals | `map-pin` / `anchor` | anchor = "jetty" metaphor |
| Routes | `route` | |
| Schedules | `calendar-clock` | |
| Fare rules | `tag` | |
| Cash sessions / till | `calculator` | drawer metaphor |
| Payments / refunds | `banknote` / `rotate-ccw` | |
| Reports | `chart-column` | |
| Audit log | `history` | |
| Devices / offline sync | `tablet-smartphone` | revoked → `smartphone-off` |
| Settings | `settings-2` | |
| Members | `user-round-cog` | |
| Documents | `file-text` | expired → `file-warning` |
| Notifications log | `mail` | |
| Profile / account | `circle-user-round` | |
| Logout | `log-out` | |

## Actions

| Action | Icon |
|---|---|
| Create | `plus` |
| Edit | `pencil-line` |
| Delete / void | `trash-2` / `ticket-x` |
| Search | `search` (⌘K → `command`) |
| Filter | `list-filter` |
| Export / download | `download` |
| Print (manifest) | `printer` |
| Refresh / retry | `refresh-cw` |
| Copy ref | `copy` → `check` on copied |
| QR display | `qr-code` |
| Camera scan | `camera` / `switch-camera` (flip) |
| Check-in | `log-in` |
| Depart | `ship` + `arrow-right` (or `navigation`) |
| Arrive | `anchor` |
| Close trip | `circle-check-big` |
| Hold | `octagon-pause` |
| Release hold | `octagon-x` → resolve |
| Confirm payment | `badge-check` |
| Lock / sudo gate | `lock-keyhole` |
| MFA | `shield` / `smartphone` |
| Connectivity | `wifi` / `wifi-off` / `cloud-off` |
| Sync pending | `loader-pinwheel` (spin) / `cloud-upload` |
| Expand row | `chevron-down` |
| Date range | `calendar-days` |
| Locate on map | `map-pin` |
| Warning banner | `triangle-alert` |
| Info banner | `info` |
| Success | `circle-check` |
| Drag handle | `grip-vertical` |

## Imagery

### Photography (public site)

Source: Unsplash/Pexels, optimized to AVIF/WebP via `vite-imagetools`,
`srcset` + lazy-loading. Direction: *warm West-African waterways —
golden hour, motion, human scale.* Specific search terms / shot list:

| Slot | Query / brief |
|---|---|
| Hero (home) | "Lagos lagoon ferry", "passenger boat Africa", jetty at dawn with commuters boarding — wide, water 2/3 of frame |
| Route cards | "wooden jetty", "waterfront terminal", per-corridor shot |
| Terminal cards | aerial/elevation of the jetty, signage visible |
| Value props | boarding queue, life jackets, captain at helm |
| Trust strip | real boats moored, crew in uniform |
| About/CTA | crew docking a vessel, rope over cleat — hands detail |
| 404 / error | calm flat water, fog — "nothing here" mood |
| Notices banner art | overcast water, subtle |

License-check every asset; record source+author in
`public/assets/CREDITS.md` (Unsplash license).

### Vessel & terminal photos (portal)

Uploaded per-tenant via `OperatorBranding`/admin later; ship a neutral
placeholder: flat-illustrated boat silhouette on `--water-100`, and a
map-pin pinplate for terminals without photos.

### Illustrations & empty states

Custom duotone illustrations (water-700 ink on sand-100 wash), single
line-art style, ~1.5px strokes. Required empty-state art:

- No trips today → dock + calm water
- No bookings → open ticket
- No alerts → clear sky / lighthouse
- No manifests → clipboard
- No devices → phone + cloud
- Search empty → compass over water
- Offline → cloud + checkmark "working offline"

### Avatars & misc

- User avatars: initials on per-user hue (hash of email → HSL)
- QR tickets: crisp, `qrcode.react` at 256px, quiet zone respected,
  mono ref below
- Favicon: wave glyph in brand color; manifest icons 192/512 + maskable
- `og:image`: hero crop + wordmark
