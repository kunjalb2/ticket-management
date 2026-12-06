# Implementation Plan: Dashboards, Ticket Listing & Reporting

**Branch**: `005-dashboards-ticket-listing-reporting` | **Date**: 2026-10-31 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/005-dashboards-ticket-listing-reporting/spec.md`

## Summary

Add read-only analytics and an upgraded shared ticket list on top of the
existing ticket core (003) and AI assignment (004): a single role-shaped
dashboard endpoint (Super Admin org stats + team/member reporting, Team
Leader team overview + approval queue + decision history, Support member
assigned-work breakdown, Team Member raised-tickets view with activity
feed) and an expanded `GET /api/tickets` with free-text search, six
combinable filters, and severity-aware sorting. No new persisted state —
every number is computed at read time from `tickets` and `ticket_history`;
the only schema-adjacent change is the additive `updated_at` field on the
`Ticket` response.

## Technical Context

**Language/Version**: Python 3.12 (backend), TypeScript 5.x strict (frontend)

**Primary Dependencies**: FastAPI, Pydantic v2, SQLAlchemy 2.0 (async), Alembic; React + Vite, TanStack Query, openapi-fetch (typed client regenerated from `/openapi.json`), Tailwind

**Storage**: MySQL (existing; no schema changes in this feature)

**Testing**: pytest + pytest-asyncio (backend integration tests, existing suite in `backend/tests/integration/`); Vitest + Testing Library (frontend, existing pattern in `frontend/src/features/**/**.test.tsx`)

**Target Platform**: Web (FastAPI server + browser SPA), Windows/Linux dev

**Project Type**: Web application (existing `backend/` + `frontend/`)

**Performance Goals**: Any dashboard or filtered/sorted list renders within 3 s at seeded volume (hundreds of tickets, multiple teams/members) — SC-004

**Constraints**: All scoping enforced server-side before filtering (FR-008); no new roles/statuses; filters must be purely narrowing (AND semantics); priority sort uses explicit severity rank, never alphabetical (FR-014)

**Scale/Scope**: 4 dashboard shapes × 3 backend roles (+1 derived Support-team context), 1 expanded list endpoint, ~2 new frontend pages/views; no DB migration

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Notes |
|-----------|--------|-------|
| I. Simplicity First | PASS | No new entities, services beyond one `dashboard_service`, one extended list query; no pagination/export/caching (all out of scope per spec) |
| II. Type Safety Everywhere | PASS | All new payloads are Pydantic v2 schemas; frontend types regenerated from OpenAPI; discriminated dashboard payload typed per role |
| III. Test-First Development | PASS | Every FR gets failing integration tests first (per-role dashboard scoping, 3+-filter combinations, priority sort order); regression test locks the existing 003 visibility rule where retained |
| IV. Clean API Contract | PASS | One additive response field (`updated_at`) + one new endpoint + additive query params; `contracts/api.md` updated; non-breaking |
| V. Async by Default | PASS | All new endpoints async; aggregation via SQLAlchemy async selects; no schema change ⇒ no migration needed (Alembic gate satisfied trivially) |
| VI. Simple Data Flow | PASS | Router → `dashboard_service`/`ticket_service` functions → existing models → response schemas; no raw rows cross boundaries |
| VII. AI Override Auditable | N/A→PASS | This feature only *reads* history (incl. AI events) through the existing visibility rules; no AI decision path touched |

**Gate result**: no violations. Re-checked after Phase 1 design — see
research.md D2/D4 for the two design tensions (list-scope evolution for
team leaders; priority sort mechanism), both resolved without amending the
constitution.

## Project Structure

### Documentation (this feature)

```text
specs/005-dashboards-ticket-listing-reporting/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output (read models over existing tables)
├── quickstart.md        # Phase 1 output
├── contracts/
│   └── api.md           # Phase 1 output (dashboard + expanded list contract)
└── tasks.md             # Phase 2 output (/speckit-tasks — NOT created here)
```

### Source Code (repository root)

```text
backend/
├── app/
│   ├── api/
│   │   └── dashboard.py             # NEW: GET /api/dashboard
│   ├── services/
│   │   ├── dashboard_service.py     # NEW: role-scoped aggregations
│   │   └── ticket_service.py        # EXT: list_tickets search/filter/sort
│   ├── schemas/
│   │   ├── dashboard.py             # NEW: role-shaped payload models
│   │   └── ticket.py                # EXT: TicketOut.updated_at
│   └── main.py                      # EXT: register dashboard router
└── tests/
    └── integration/
        ├── test_dashboard.py        # NEW: per-role scoping + aggregates
        ├── test_ticket_filters.py   # NEW: search, 3+ filter combos, sorts
        └── test_role_matrix.py      # EXT: leader team-scope regression

frontend/
└── src/
    ├── api/schema.d.ts              # REGENERATED from /openapi.json
    ├── features/
    │   ├── dashboard/
    │   │   ├── DashboardPage.tsx    # NEW: role-driven dashboard view
    │   │   ├── DashboardPage.test.tsx
    │   │   └── hooks.ts             # NEW: useDashboard (TanStack Query)
    │   └── tickets/
    │       ├── TicketsPage.tsx      # EXT: search/filter/sort bar
    │       ├── TicketsPage.test.tsx # EXT: combined-filter scenarios
    │       └── hooks.ts             # EXT: useTickets params
    └── App.tsx                      # EXT: /dashboard route
```

**Structure Decision**: Extend the existing two-project layout. One new
backend router/service/schema trio mirrors the established per-feature
pattern (`api/*.py` → `services/*.py` → `schemas/*.py`); frontend work
extends the existing `features/tickets` module and adds a sibling
`features/dashboard` module, consuming the regenerated typed client.

## Complexity Tracking

> No constitution violations — table intentionally empty.

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| (none) | — | — |
