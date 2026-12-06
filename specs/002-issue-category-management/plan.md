# Implementation Plan: Issue Category Management

**Branch**: `002-issue-category-management` | **Date**: 2026-10-30 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/002-issue-category-management/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

Build the issue-category catalog that the future ticket workflow will route
by: Super Admin creates, edits, deactivates, and reactivates categories, each
carrying a "Needs Approval" boolean that later decides Team-Leader approval vs
direct assignment. Every signed-in user can read the active category list, and
any category — including a deactivated one — remains resolvable by ID forever
(soft deactivation, never deletion). Technical approach: one new `categories`
table (mirroring the existing `teams` pattern) with an Alembic migration,
FastAPI router + service + Pydantic schemas reusing 001's `require_role` /
session-auth dependencies, and one admin management screen in the React
frontend plus typed API types regenerated from the OpenAPI schema.

## Technical Context

**Language/Version**: Python 3.12 (backend), TypeScript 5.x on Node 20+ (frontend) — unchanged from 001

**Primary Dependencies**: FastAPI, Pydantic v2, SQLAlchemy 2.0 (async), Alembic, asyncmy, React 18, Vite, Tailwind CSS, TanStack Query v5, openapi-typescript + openapi-fetch — all already in the project; **no new dependencies**

**Storage**: MySQL 8 (via SQLAlchemy 2.0 async + Alembic migration `0002`)

**Testing**: pytest + pytest-asyncio (backend: unit + API integration, reusing `tests/conftest.py` fixtures); Vitest + React Testing Library (frontend)

**Target Platform**: Web (browsers, evergreen); stateless ASGI backend

**Project Type**: Web application (backend API + SPA frontend)

**Performance Goals**: Category list and by-ID flag lookup respond in under 1s perceived (SC-002/SC-005); creating 5 categories interactively in under 3 minutes (SC-001 — interaction-bound, not system-bound)

**Constraints**: Only Super Admin mutates categories, enforced server-side per request (FR-012, Constitution IV boundary); deactivated categories MUST stay resolvable by ID indefinitely (FR-008) — no hard delete anywhere; flag absent-vs-false must stay distinct on update (FR-007)

**Scale/Scope**: Internal org tool: dozens of categories at most. Tiny surface: 5 API endpoints, 1 admin screen, 1 migration, 1 model, 1 service.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | Principle | Gate Question | Status |
|---|-----------|---------------|--------|
| I | Simplicity First | Is every layer/dependency justified by a current requirement? | PASS — one table, one service module, one router, one screen; reuses 001's auth/role/db dependencies wholesale; no repository pattern, no caching, no new dependency. |
| II | Type Safety Everywhere | Pydantic v2 schemas + typed SQLAlchemy model + strict mypy/TS; single type source of truth? | PASS — `CategoryOut/Create/Update` Pydantic v2; typed mapped columns; frontend types regenerated from OpenAPI (001 research D3). |
| III | Test-First | Failing-test-first for every FR; integration tests happy + error path per endpoint? | PASS — pytest unit tests for service rules (uniqueness, flag semantics, idempotent deactivate) and API integration tests per endpoint including role matrix. |
| IV | Clean API Contract | Frontend talks only through the HTTP API; OpenAPI in sync? | PASS — contracts/api.md defines the contract; no new cross-layer channels. |
| V | Async & Scalable | All I/O async; schema change via Alembic; no in-process state? | PASS — async endpoints/sessions; migration `0002` upgrades and downgrades cleanly; category data lives in MySQL only. |
| VI | Transparent Data Flow | Single readable path? | PASS — router → `category_service` function → `Category` model → Pydantic schema; identical shape to `team_service`. |
| VII | AI-Assisted Decisions | AI-generated recommendations involved? | N/A — no AI in this feature. The "Needs Approval" flag is human-configured configuration, not a recommendation. |

**Post-design re-check (Phase 1)**: PASS — data-model.md and contracts/api.md
add no violations. Every endpoint in contracts/api.md declares its required
role; the by-ID GET deliberately serves inactive categories to any
authenticated user (that is FR-008's historical-resolution requirement, not a
leak — the response contains only name/description/flag/status).

## Project Structure

### Documentation (this feature)

```text
specs/002-issue-category-management/
├── plan.md              # This file (/speckit-plan command output)
├── research.md          # Phase 0 output (/speckit-plan command)
├── data-model.md        # Phase 1 output (/speckit-plan command)
├── quickstart.md        # Phase 1 output (/speckit-plan command)
├── contracts/           # Phase 1 output (/speckit-plan command)
│   └── api.md           # HTTP API contract (endpoint-level, role-gated)
├── checklists/
│   └── requirements.md  # Spec quality checklist (/speckit-specify output)
└── tasks.md             # Phase 2 output (/speckit-tasks command - NOT created by /speckit-plan)
```

### Source Code (repository root)

```text
backend/
├── alembic/
│   └── versions/
│       └── 0002_create_categories.py   # NEW: categories table (up + down)
├── app/
│   ├── api/
│   │   └── categories.py               # NEW: 5 endpoints, role-declared via require_role
│   ├── models/
│   │   └── category.py                 # NEW: Category model (TimestampMixin, Base)
│   ├── schemas/
│   │   └── category.py                 # NEW: CategoryCreate / CategoryUpdate / CategoryOut
│   ├── services/
│   │   └── category_service.py         # NEW: uniqueness (trimmed, case-insensitive), flag semantics, soft activation
│   └── main.py                         # EDIT: register categories router
└── tests/
    ├── unit/
    │   └── test_category_service.py    # NEW
    └── integration/
        ├── test_categories.py          # NEW: happy + error paths per endpoint
        └── test_role_matrix.py         # EDIT: add /api/categories cases

frontend/
├── src/
│   ├── api/
│   │   └── schema.d.ts                 # REGENERATED from /openapi.json (npm run generate-api)
│   └── features/
│       └── categories/
│           ├── CategoriesPage.tsx      # NEW: admin management (list, create, edit, deactivate/reactivate)
│           └── CategoriesPage.test.tsx # NEW
└── (App.tsx)                           # EDIT: route + nav entry for admin
```

**Structure Decision**: Same web-application layout as 001 — this feature is
purely additive to the existing two apps: one migration, one model/service/
router trio mirroring `teams`, one admin screen mirroring `TeamsPage`. No new
top-level structure, no new tooling (Constitution I).

## Complexity Tracking

> No Constitution violations to justify — table intentionally empty.

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| — | — | — |
