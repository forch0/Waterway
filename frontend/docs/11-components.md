# 11 — Component Inventory

Build order respects the tree: `ui/` primitives → `data/` composites →
`domain/` → `layout/` → feature pages. Each entry: props sketch, states.

## `components/ui/` (shadcn-style primitives)

`Button` (primary/secondary/ghost/danger/link · sm/md/lg · loading,
icon slots) · `IconButton` · `Input` `Select` `Combobox` (terminal/route
pickers) · `DatePicker` `DateRangePicker` `TimePicker` · `Stepper`
(qty) · `Checkbox` `Switch` `RadioGroup` · `Dialog` `Sheet` (drawer)
`Popover` `Tooltip` · `Tabs` · `Accordion` · `DropdownMenu` ·
`CommandPalette` (⌘K) · `Toast` · `Skeleton` · `Spinner` (inline only) ·
`Avatar` (initials) · `Badge`/`Chip` · `Progress` · `Separator` ·
`Card` · `Alert`/`Banner` · `ScrollArea` · `EmptyState` (illustration +
title + hint + CTA) · `ErrorState` (title + retry).

## `components/data/` — list machinery

| Component | Job | States |
|---|---|---|
| `DataTable` | TanStack wrapper: sort/filter/paginate/column-visibility/density | loading skeleton, empty, error |
| `FilterBar` | chips + selects → URL search params | compact collapse on mobile |
| `Pagination` | cursor/page controls | |
| `StatsCard` | KPI: label, value (mono), delta, sparkline | loading, negative/positive delta tint |
| `EntityDrawer` | right sheet: title, actions, tabs slot | |
| `ConfirmDialog` | title + consequence summary + confirm (danger variant for destructive) | |
| `DetailField` | label+value row (mono values) | |
| `Timeline` | vertical event stream (audit, payment history) | |
| `SearchInput` | `/`-focused debounced | |

## `components/domain/` — the vocabulary

| Component | Props | Notes |
|---|---|---|
| `TripStatusBadge` | `status` | fixed color map, pulse when `boarding` |
| `PaymentBadge` `AlertBadge` `IncidentBadge` `NoticeBadge` `SyncBadge` `CredentialBadge` | `status` | same fixed-vocabulary rule |
| `MoneyText` | `kobo`, `currency` | `₦` + tabular; `size` prop |
| `RefChip` | `ref` | mono, copy-on-click, truncated middle |
| `DateTime` `TimeAgo` `RelativeDelta` | iso, tz | operator tz; "in 42m" / "42m ago" |
| `SeatBar` | `sold, capacity` | fill + "N left" (red under 10%) |
| `QRTile` | `payload, ref` | 256px + copyable ref + print |
| `ReadinessDots` | `crew, checklist, vessel, holds` | 4 dots → tooltip detail |
| `TripTimeline` | `status` | horizontal stepper on trip detail |
| `ConnBadge` | `online, queued` | wifi icon + queue count |
| `NoticeRibbon` | `notice` | public dismissible banner |
| `SailingCard` | `trip, fares` | public result card |
| `VesselCard` `TerminalCard` `RouteCard` | entity | photo/map variants |
| `ScanFeedback` | `result` | full-screen green/amber/red flash |
| `ManifestRoster` | `manifest` | searchable, boarded toggles |
| `BrandMark` | `operator` | logo or wordmark fallback |
| `WeekdayPicker` | `days[]` | SMTWTFS chip row |
| `CloseoutSheet` | `session` | expected/declared/variance |
| `MapView` | `points, polylines` | MapLibre wrapper |

## `components/layout/`

`PublicHeader` `PublicFooter` `NoticeRibbon` · `AppShell` `Sidebar`
`TopBar` `OperatorSwitcher` `UserMenu` `NotifTray` `SudoGate` (modal) ·
`PageHeader` (title, subtitle, action slot) · `OfflineBanner`
(read-only degrade) · `RouteError` `NotFound` `Forbidden`.

## Cross-cutting hooks & utils (`lib/`)

`useSession` `useMembership` `useCan(cap)` `useOperator` ·
`useConnectivity` `useOutbox` `useManifest` (idb) ·
`useDebounced` `useUrlState` · `formatMoney` `formatDate` `refToDisplay`
· `api` client (CSRF, envelope, `ApiError`) · `idempotencyKey()` ·
`hmacVerifyTicket` (port of backend `signing.py` logic).

## Storybook

All `ui`+`domain` components catalogued (Storybook 8): every variant +
every state — doubles as the design QA surface and the portfolio's
living style guide.
