# Contract: Shared UI Components

Feature: `006-frontend-ui-modernization` · Date: 2026-11-01

Design-system primitives under `frontend/src/components/ui/`. These are the
internal UI contract for this feature: every page builds from them; pages
MUST NOT hand-roll their own button/badge/skeleton/modal styling. Props are
TypeScript types (strict, no `any`); domain enums come from
`src/api/client.ts` (generated contract), never redeclared.

## `Button`

| Prop | Type | Notes |
|---|---|---|
| `variant` | `"primary" \| "secondary" \| "destructive"` | default `"secondary"` |
| `size` | `"sm" \| "md"` | default `"md"` |
| `loading` | boolean | shows spinner, disables |
| standard button props | — | `type`, `onClick`, `disabled`, … |

Visible focus ring on keyboard focus (FR-032). Primary actions ("New Team"
etc.) use `variant="primary"`.

## `Badge`

| Prop | Type | Notes |
|---|---|---|
| `kind` | `"status" \| "priority"` | selects color+icon map |
| `value` | `TicketStatus` \| `TicketPriority` | typed from generated contract |

Single mapping (research D8): status → semantic color + lucide icon + human
label; color is never the only signal (icon + text always present —
FR-033). Unknown enum value (API drift) renders a neutral badge, not a
crash.

## `Card`

Container enforcing the elevation hierarchy: `elev="flat" \| "raised"`,
optional `title`/`actions` header. All dashboard tiles and detail sections
use it.

## `EmptyState`

| Prop | Type |
|---|---|
| `icon` | lucide icon component |
| `title` | string |
| `message?` | string |
| `action?` | `{ label, onClick }` |

Rendered by every list when its query returns zero rows (FR-023).

## `Skeleton`

`Skeleton` + preset composites (`SkeletonTable rows`, `SkeletonCards`) used
while TanStack Query is pending (FR-023). Test contract: presence while
loading, absence after resolve.

## `Modal`

| Prop | Type | Notes |
|---|---|---|
| `open` | boolean | controlled |
| `onClose` | () => void | Escape, backdrop click, and close button all call it |
| `title` | string | rendered as `aria-labelledby` target |
| `children` | form content | — |

Behavior contract (FR-031): portal; on open, focus enters dialog; Tab /
Shift+Tab cycle within; Escape closes; on close, focus returns to the
trigger; background scroll locked; `role="dialog"`, `aria-modal="true"`.

## `Toaster` / `useToast()`

`useToast().show({ kind: "success" | "error", message })`. Viewport
bottom-right, stacks, auto-dismiss 5 s, `aria-live="polite"` (success) /
`role="alert"` (error), never blocks the page (FR-029/FR-030). One
provider in the app shell; features call it from mutation callbacks.

## `DataTable`

| Prop | Type |
|---|---|
| `columns` | `{ key, header, render(row), align? }[]` |
| `rows` | `T[]` |
| `rowAction?` | link/action per row (never inline edit controls — FR-010) |
| `emptyState` | `EmptyState` props |

Sticky `thead` while scrolling (FR-025); responsive collapse: below the
`md` breakpoint renders each row as a stacked card with column labels
(FR-026).

## `Pagination`

| Prop | Type |
|---|---|
| `page` | number ≥ 1 |
| `pageSize` | number (default 20) |
| `total` | number |
| `onPageChange` | (page) => void — writes `?page=` |

Shows range + prev/next (+ compact page numbers); hides itself when
`total ≤ pageSize`. Out-of-range page (last item deleted) clamps to the
last valid page (spec edge case).

## `FilterBar`

Grouped collapsible filter panel (FR-027): trigger labeled "Filters" with
active-count badge; groups (`Search`, `Status`, `Priority`, …) rendered as
labeled control clusters; "Clear all" resets to defaults. Controlled via
the owning page's URL-state helper (research D3) — FilterBar itself is
stateless.

## `DonutChart` / `BarChart` (SVG, research D5)

| Prop | DonutChart | BarChart |
|---|---|---|
| `data` | `{ label, value, color }[]` | `{ label, value }[]` |
| `total?` | center total label | — |
| aria | `role="img"` + `aria-label` summarizing values | same |

Zero data → renders `EmptyState` message instead of empty axes (FR-016).
Adjacent data tables remain the accessible source of the same numbers.
