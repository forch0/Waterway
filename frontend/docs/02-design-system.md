# 02 — Design System

Maritime identity: deep water, signal colors, editorial typography.
Two moods — the public site is bright and editorial; the portal is a
dense instrument panel (light default, dark mode available).

## Color tokens

### Brand core (all surfaces)

| Token | Hex | Role |
|---|---|---|
| `--water-950` | `#07212E` | Deepest navy — public footer, dark-mode canvas |
| `--water-900` | `#0B3245` | Primary dark |
| `--water-700` | `#0F5670` | Primary — links, primary buttons |
| `--water-600` | `#12708C` | Hover state |
| `--water-500` | `#1A8CA8` | Accent teal — charts, highlights |
| `--water-300` | `#6FC3D5` | Soft accent — map water, decorative |
| `--water-100` | `#DCEFF5` | Tint background — selected rows, info banners |
| `--water-50`  | `#F2F9FC` | Page tint |
| `--sand-500`  | `#C89B5A` | Warm accent — badges, local-craft touches |
| `--sand-100`  | `#F7F0E4` | Secondary tint — marketing sections |

Neutrals: Tailwind `slate` scale. Canvas `#F8FAFB`, cards `#FFFFFF`,
borders `slate-200/60`.

### Semantic status — fixed vocabulary (mirrors backend enums)

| Domain state | Token | Visual |
|---|---|---|
| trip `scheduled` | `sky-600` | outlined badge |
| trip `boarding` | `amber-600` | filled + gentle pulse (live) |
| trip `departed` | `indigo-600` | filled |
| trip `arrived` | `teal-600` | filled |
| trip `closed` | `slate-500` | muted filled |
| trip `cancelled` | `red-600` | muted outline + strikethrough time |
| payment `initiated` | `slate-500` | outline |
| payment `settled` | `emerald-600` | filled |
| payment `refunded` | `orange-600` | filled |
| payment `failed` / `abandoned` | `red-600` / `slate-500` | outline |
| checklist `passed` | `emerald-600` | check |
| checklist `failed` / hold | `red-600` | alert |
| alert `open` | `red-600` | pulse + count |
| alert `acknowledged` | `amber-600` | solid |
| alert `resolved` | `emerald-600` | check |
| incident `reported` | `amber-600` | flag |
| incident `verified` | `sky-600` | badge-check |
| incident `resolved` | `emerald-600` | check |
| notice `active` | `emerald-600` | filled |
| notice `expired` / `draft` | `slate-500` / `sky-600` | muted |
| sync `queued` / `synced` / `conflict` | `amber` / `emerald` / `red` | dots |

Severity ladder (alerts/incidents): `info`=sky, `warning`=amber,
`critical`=red. Never use red for anything but `critical` and `failed`.

### White-label theming

`OperatorBranding` supplies `primary_color`, `secondary_color`, `logo`,
`favicon`, `support_email`. Applied as a CSS-variable override on
`--brand-*` tokens — the public storefront picks it up at runtime from
`GET /api/v1/public/operators/<slug>` (branding payload); the portal
uses the active operator's brand for the sidebar logo + accent only.
Components reference `--brand-*` (alias of `--water-*` by default),
never hard-coded hex. Contrast guard: if brand primary fails WCAG AA on
white, fall back to `--water-700` for text uses (logo/fills still honor
the brand).

## Typography

| Use | Font | Notes |
|---|---|---|
| UI / marketing | **Inter** (400/500/600/700) | `font-feature-settings: "cv11","ss01"` |
| Display (public hero/headlines) | **Sora** | geometric, pairs with Inter |
| Numeric/mono | **JetBrains Mono** or Inter `tabular-nums` | refs, times, ₦ amounts, QR payloads |

Scale (rem): `12/13` captions · `14` body-dense (portal tables) · `16`
body (public) · `20` card titles · `24` page titles · `32/40/56` display.
Line-height 1.5 body, 1.2 headings. All money and times use
`tabular-nums`. Currency: `₦` + thousands separators via
`<MoneyText>` (kobo → ₦).

## Spacing, radius, elevation

- Spacing: 4px base — portal density `13–14px` text, `8px` control gaps;
  public `16px` text, `12px` control gaps
- Radius: `6` inputs/buttons · `10` cards · `16` modals · `full` chips
- Elevation: flat-first design; `shadow-sm` cards, `shadow-md` popovers,
  `shadow-lg` modals — no heavy shadows
- Focus: `2px` `--water-500` ring, always visible (a11y)

## Motion

- Durations: `120ms` hovers · `200ms` reveals · `300ms` page transitions
- Easing: `ease-out` in, `ease-in-out` move
- `framer-motion` for: page fade/slide, list stagger on dashboards,
  scan-success flash on the boarding screen
- `prefers-reduced-motion`: all animation collapses to opacity fades
- Live indicators (boarding trip, open alert) = CSS pulse on badge dot

## Dark mode

Portal supports `light`/`dark`/`system` (persisted per user). Dark
canvas `--water-950`, surfaces `slate-900`, status colors shift +100
lightness. Public site stays light-only — white-label brand colors are
specified against light surfaces.

## Density modes

Portal tables ship `comfortable` and `compact` — `compact` for
dispatch/manifest surfaces (28px rows). Toggle in the user menu,
persisted per user.
