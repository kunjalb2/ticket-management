# Implementation Plan: Frontend UI/UX Modernization

**Branch**: `006-frontend-ui-modernization` | **Date**: 2026-11-01 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/006-frontend-ui-modernization/spec.md`

## Summary

Rework the frontend presentation layer only: replace tab state with real URL
routing (list, detail, and dedicated create routes per entity, role-gated and
refresh-safe); move all create/edit forms out of list views into modals or
dedicated routes; apply one design system (tokens, badges with icons,
elevation, empty states, skeletons); rebuild the dashboard as a role-aware
landing page with color-coded KPI tiles, charts, and a "Needs Attention"
section; fix number formatting app-wide; add client-side pagination, sticky
headers, grouped filter bars, and toast feedback; harden modal/keyboard/ARIA
accessibility. The backend API, data model, and business rules are frozen —
all data comes from the existing OpenAPI contract.

## Technical Context

**Language/Version**: TypeScript 5.5 (strict), React 18.3, Node 20+

**Primary Dependencies**: Vite 5, Tailwind CSS 3.4, TanStack Query 5,
openapi-fetch (typed client from generated `src/api/schema.d.ts`),
**new:** react-router-dom v7, lucide-react (icons) — see research.md D1/D4

**Storage**: N/A — no new persistence; UI state (filters, page, toasts)
lives in the URL and in-memory only. Backend MySQL API is consumed unchanged.

**Testing**: Vitest 2 + Testing Library (jsdom); tests co-located as
`*.test.tsx` per feature. Router-dependent tests use `MemoryRouter` via the
existing `test-utils.tsx`.

**Target Platform**: Modern evergreen browsers; responsive down to mobile
widths (~360px).

**Project Type**: Web SPA (Vite + React), presentation-layer rework of an
existing app.

**Performance Goals**: Route changes render instantly from cached TanStack
Query data; skeletons appear within one frame on cache miss; bundle growth
kept minimal (two small deps, no chart library — see research.md D5).

**Constraints**: Backend endpoints, OpenAPI schema, data model, business
rules, approval logic, and AI assignment are FROZEN (spec FR-034). No
`npm run generate-api` needed — the contract does not change.

**Scale/Scope**: 8 primary views + 4 entity detail routes + 4 dedicated
create routes; shared UI primitives in `src/components/ui/`; all existing
component tests updated in place.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Simplicity First | PASS | Only 2 new dependencies (router, icons), both justified in research.md; charts, toasts, and modals are small hand-rolled components instead of libraries |
| II. Type Safety Everywhere | PASS | Route params and URL state typed via react-router typed hooks; all component props typed; no `any`; domain types continue to derive from `schema.d.ts` only |
| III. Test-First (NON-NEGOTIABLE) | PASS | Every story ships failing-first component tests (routing, guards, modals, formatting, dashboard, a11y) — enforced again in tasks.md |
| IV. Clean API Contract | PASS | Zero endpoint changes; no regeneration of `schema.d.ts`; frontend keeps consuming via `src/api/client.ts` |
| V. Async by Default | PASS (N/A) | Backend untouched |
| VI. Simple Data Flow | PASS (N/A) | Backend untouched; frontend keeps hooks → openapi-fetch → API |
| VII. AI Human Override | PASS (N/A) | Approval flow UI preserved unchanged in behavior; only presentation restyled; AI fallback history rendering untouched |
| VIII. Routed, Refresh-Safe Pages | PASS | This feature IS the implementation of Principle VIII; every primary view + detail view gets a URL |
| IX. Dedicated Create/Edit Flows | PASS | This feature IS the implementation of Principle IX; modals/dedicated routes replace inline forms everywhere |

No violations; Complexity Tracking table remains empty. Post-design
re-check: design adds no further dependencies beyond D1/D4 and introduces
no layering bypass — PASS.

## Project Structure

### Documentation (this feature)

```text
specs/006-frontend-ui-modernization/
├── plan.md              # This file
├── research.md          # Phase 0 output — decisions D1–D10
├── data-model.md        # Phase 1 output — routes, URL state, UI state
├── quickstart.md        # Phase 1 output — validation guide
├── contracts/           # Phase 1 output — route table + UI component contracts
└── tasks.md             # Phase 2 output (/speckit-tasks — NOT created here)
```

### Source Code (repository root)

Backend is untouched. All changes are under `frontend/src`:

```text
frontend/src/
├── main.tsx                     # add Router provider above AuthProvider
├── App.tsx                      # becomes routed shell: layout + <Outlet/>
├── routes.tsx                   # route table (paths, elements, role guards)
├── lib/
│   └── format.ts                # number/date formatting utilities ("—", rounding)
├── components/
│   └── ui/                      # shared design-system primitives
│       ├── Button.tsx           # primary/secondary/destructive variants
│       ├── Badge.tsx            # status/priority badges (color + icon + label)
│       ├── Card.tsx             # elevation-consistent card container
│       ├── EmptyState.tsx       # icon + message + suggested action
│       ├── Skeleton.tsx         # loading skeleton shapes
│       ├── Modal.tsx            # accessible dialog (focus trap, Esc, restore)
│       ├── Pagination.tsx       # client-side pager
│       ├── FilterBar.tsx        # grouped collapsible filter panel
│       ├── DataTable.tsx        # sticky-header responsive table shell
│       ├── Toast.tsx            # provider + aria-live toast viewport
│       └── charts/
│           ├── DonutChart.tsx   # status breakdown (SVG)
│           └── BarChart.tsx     # team-wise distribution (SVG)
├── auth/
│   └── AuthContext.tsx          # unchanged behavior; consumed by guards
├── api/                         # UNCHANGED — client.ts + schema.d.ts frozen
└── features/
    ├── dashboard/               # rebuilt role-aware landing page + charts
    ├── tickets/                 # list/detail/create routes; modal edit flows
    │   ├── TicketsPage.tsx      # list only (browse/filter/paginate)
    │   ├── TicketDetailPage.tsx # from TicketDetail.tsx, routed at /tickets/:id
    │   └── NewTicketPage.tsx    # dedicated create route /tickets/new
    ├── approvals/               # ApprovalsQueue as routed list (no forms)
    ├── teams/                   # list + /teams/:id + modal create/edit
    ├── users/                   # list + /users/:id + modal create/edit
    ├── categories/              # list + /categories/:id + modal create/edit
    ├── roster/                  # routed at /roster
    └── skill-profile/           # routed at /profile
```

**Structure Decision**: Keep the existing `features/<domain>` layout and
extend it — one folder per domain now owning its list, detail, and create
pages plus domain hooks. Cross-domain design-system primitives live in
`components/ui/` (the currently empty `components/` directory), and pure
formatting helpers in `lib/`. Routing is declared centrally in
`routes.tsx` so the role→view access matrix from `App.tsx` has a single
enforcement point (mirrors the backend's `core/dependencies.py` pattern).

## Complexity Tracking

> Empty — no constitution violations to justify (see Constitution Check).
