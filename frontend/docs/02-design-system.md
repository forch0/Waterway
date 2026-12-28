# 02 — Design System

**Editorial marine.** The register is a yacht-club yearbook, not a SaaS
dashboard: deep-water photography-grade surfaces, paper-white content
sections, serif-italic accents, hairline rules, cartographic details.
Both surfaces share it — the public site leads with it, the portal keeps
it restrained (instrument panel, not brochure).

## Color tokens

### Brand core

| Token | Hex | Role |
|---|---|---|
| `--deep-900` | `#0B2A3F` | Hero canvas, sidebar, footer, primary buttons |
| `--deep-800` | `#0E3A52` | Deep secondary, avatar fills |
| `--deep-700` | `#11455F` | Deep highlight |
| `--foam` | `#A8CDD9` | Hero accents, italic-highlight text on dark, sidebar active marker |
| `--mist` | `#EAF2F6` | Soft light text on deep |
| `--sky` | `#7FB6D4` | Decorative water detail |
| `--paper` | `#FBFAF7` | Content canvas |
| `--canvas` | `#F3F1EB` | Portal background |
| `--ink` | `#10212E` | Body text on paper |
| `--ink-soft` | `#5B7180` | Secondary text |
| `--line` | `#DDE6EB` | Hairlines |
| `--line2` | `#C9D6DE` | Stronger hairline |
| `--gold` | `#C29B5C` | Premium accent (membership/marking touches) |
| `--teal` | `#2E8E8E` | Functional accent — links, active filters, corridor Line A |

### Water texture

Procedural — SVG `feTurbulence` noise layer (`fractalNoise`,
`baseFrequency 0.009/0.014`, 4 octaves) at ~50% opacity over the deep
gradient. Used on the hero, portal sidebar, and footer. No stock photos
required for v1; real photography may replace it later behind the same
`--water-texture` slot.

### Semantic status — fixed vocabulary (mirrors backend enums)

Rendered as *italic serif words* on light surfaces (never filled pills),
colored squares/dots only in dense ops contexts:

| Domain state | Token | Notes |
|---|---|---|
| trip `boarding` | `amber #D99A3D` | + blinking indicator |
| trip `scheduled` | `sky #4A8EBB` | |
| trip `departed` | `indigo #6B70B8` | |
| trip `arrived` | `teal #2E8E8E` | |
| trip `closed` | `grey #8A9488` | |
| trip `cancelled` | `red #D45B4E` | + strikethrough time |
| payment `settled` | `green #3F9E6E` | |
| payment `refunded` | `amber` | |
| payment `failed` | `red` | |
| alert `open` | `red` | pulse |
| alert `acknowledged` | `amber` | |
| alert `resolved` | `green` | |
| checklist `passed`/`failed` | `green`/`red` | |
| sync `queued`/`synced`/`conflict` | `amber`/`green`/`red` | |

### White-label theming

`OperatorBranding` → CSS-var overrides: `--brand-deep` (hero/sidebar/
buttons), `--brand-accent` (links, italic highlights). Defaults are
`--deep-900`/`--teal`. The public storefront applies them at runtime;
portal uses brand color only for the sidebar wordmark block + accents.
Contrast guard: brand colors failing WCAG AA on paper fall back for
text uses.

## Typography

| Use | Font | Notes |
|---|---|---|
| Body / UI | **Inter** 400/500/600 | `font-feature-settings:"cv11"` |
| Display + accents | **Playfair Display** 500/600 + *italic* | headlines mix roman + italic words; statuses as italic serif |
| Mono | **JetBrains Mono** 400/500/600 | times, refs, ₦ amounts, kickers (uppercase, `letter-spacing:.15–.28em`) |

Scale: kickers `11px` mono uppercase · captions `12` · body `14–16` ·
card titles `16` · page titles `22` (roman + italic accent word) ·
display `clamp(34–84px)` roman + italic mix · stat numerals Playfair
italic `52px`.

Rules: headline italics on the *functional* word ("Today's *departures*",
"Ops *board*", "*thirty-five* minutes"); kickers always mono; all times/
money/refs tabular mono.

## Spacing, radius, elevation

- Spacing generous on public (sections `96px` apart), denser portal
- Radius: `999px` pills (buttons) · `14px` cards · `8px` inputs — soft
  but never bubbly; no zero-radius brutalism
- Elevation: border-first (`1px --line`); one soft shadow for
  overlapping cards `0 18px 40px -18px rgba(16,33,46,.14)`
- Rules: hairlines over heavy borders — tables use `1px var(--line)`
  rows only

## Motion

- `150–250ms` ease-out fades/slides; staggered card reveals
- Status "blinking" = stepped opacity (departure-board energy):
  `steps(2) 1.1–1.3s`
- `prefers-reduced-motion` → opacity fades only

## Dark surfaces

Deep surfaces are *always* the marine texture — the portal has no
light↔dark theme switch; sidebar is deep-water by design, content is
paper. Public site stays light-first.

## Voice

Editorial, unhurried, slightly literary: "Cross the lagoon. Thirty-five
minutes, guaranteed seat." Sentence case body; kickers uppercase mono;
no exclamation marks.
