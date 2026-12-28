# 01 — Stack & Foundation

The frontend's quality bar must match the backend's: typed, tested,
linted, auditable. Every choice below is deliberate.

## Toolchain

| Concern | Choice | Why |
|---|---|---|
| Build | **Vite + React 19 + TypeScript (strict)** | Fast HMR, ESM-native, `strict` + `noUncheckedIndexedAccess` |
| Routing | **TanStack Router** | Type-safe routes, URL state as the source of truth for filters (shareable ops views) |
| Server state | **TanStack Query** | Caching, stale-while-revalidate, optimistic boarding mutations, retry semantics for jetty-grade connectivity |
| Client state | **Zustand** (minimal) | Auth session, operator context, connectivity flag. *Not* for server data |
| Tables | **TanStack Table** | Headless — every list page shares sorting/filtering/column-visibility |
| Forms | **react-hook-form + zod** | Schemas shared between public checkout and portal forms |
| Styling | **Tailwind v4 + shadcn/ui (Radix primitives)** | Token-driven, accessible primitives, no runtime CSS cost |
| Icons | **lucide-react** | One icon language across both surfaces |
| Charts | **Recharts** | Dashboard KPIs, revenue/reconciliation trends |
| Maps | **MapLibre GL JS** | Terminal/route map (PostGIS lat/lngs), open-source, no API key |
| QR | `qrcode.react` (render) + `@zxing/browser` (scan) | Boarding scanner + ticket display |
| PWA | `vite-plugin-pwa` + `idb` | Offline boarding: manifest cache + scan queue |
| HTTP | `ofetch` wrapper around `fetch` | CSRF header injection, envelope unwrapping, typed errors |
| Testing | **Vitest + Testing Library + Playwright + msw** | Unit → component → e2e, API mocked via MSW handlers |
| Lint | **eslint (typescript-eslint) + prettier + stylelint** | `eslint-plugin-jsx-a11y` enforced |

## Folder structure

```
frontend/
├── docs/                    # this doc suite
├── public/                  # static assets, manifest, icons
├── src/
│   ├── app/                 # router root, providers, error boundaries
│   ├── api/                 # generated/hand-typed client per domain,
│   │                        #   typed to backend serializers
│   ├── components/
│   │   ├── ui/              # shadcn primitives (button, dialog, table…)
│   │   ├── data/            # DataTable, FilterBar, Pagination, EmptyState
│   │   ├── domain/          # TripStatusBadge, MoneyText, RefChip, QRTile…
│   │   └── layout/          # AppShell, Sidebar, TopBar, PublicHeader
│   ├── features/
│   │   ├── auth/            # login, MFA, sudo gate, invitations
│   │   ├── booking/         # public funnel + lookup
│   │   ├── ops/             # trips, dispatch, monitoring, incidents
│   │   ├── boarding/        # scanner + offline queue (see 10)
│   │   ├── money/           # POS, tills, refunds, reports
│   │   ├── registry/        # vessels, crew, network, safety, devices
│   │   └── settings/        # operator profile, branding, members
│   ├── lib/                 # tokens, formatters, permissions hooks,
│   │                        #   connectivity, idb helpers
│   ├── styles/              # tokens.css, fonts, tailwind entry
│   └── workers/             # service worker, sync engine
├── tests/                   # e2e specs + MSW handlers
└── index.html
```

Rule: **features own their queries and components**; shared code earns
promotion to `components/` or `lib/` only on second use.

## Conventions

- Path alias `@/` → `src/`. No deep relative imports.
- All money via `<MoneyText kobo={…} />` — never ad-hoc formatting.
- All timestamps via `<DateTime />`/`formatRelative` — operator timezone.
- All public refs via `<RefChip ref="bkg_…" />` — mono, copy-on-click.
- API errors flow through one `ApiError` type → toast + field mapping.
- Permissions are *display logic* too: a `useCan('booking:refund')`
  hook that reads the membership role — no hidden buttons that 403.

## Quality gates (mirrors backend CI)

- `tsc --noEmit` clean, `eslint` clean, `prettier --check` clean
- Vitest unit + component tests; Playwright e2e for the golden paths
  (guest booking, agent sale, offline scan batch)
- `npm audit` gate; bundle-size budget reported in CI
- A11y: axe in component tests; keyboard-complete flows

## Environments

`VITE_API_BASE` → `http://localhost:8001/api/v1` dev. MSW runs the same
handlers in tests and in `npm run dev:mock` (UI work without backend).
