# Implementation Plan: User & Team Management

**Branch**: `001-user-team-management` | **Date**: 2026-10-30 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/001-user-team-management/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

Build the provisioning foundation for the Ticket Management System: Super
Admin manages teams (create/edit/deactivate, exactly one leader each) and
users (create/edit/deactivate, role + single-team assignment), Team Leaders
get a read-only roster of their own team, and Support Team members maintain a
skill profile (tags, years of experience, bio). All access control is
enforced server-side on every request. Email/password authentication with
revocable server-side sessions underpins every capability. Technical approach:
FastAPI async backend with SQLAlchemy 2.0 async + MySQL + Alembic, React +
TypeScript (Vite, Tailwind, TanStack Query) frontend consuming a typed client
generated from the OpenAPI schema.

## Technical Context

**Language/Version**: Python 3.12 (backend), TypeScript 5.x on Node 20+ (frontend)

**Primary Dependencies**: FastAPI, Pydantic v2, SQLAlchemy 2.0 (async), Alembic, asyncmy (MySQL async driver), argon2-cffi (password hashing), openapi-typescript + openapi-fetch (typed API client), React 18, Vite, Tailwind CSS, TanStack Query v5

**Storage**: MySQL 8 (via SQLAlchemy 2.0 async + Alembic migrations)

**Testing**: pytest + pytest-asyncio (backend: unit + API integration); Vitest + React Testing Library (frontend)

**Target Platform**: Web (browsers, evergreen); backend runs as a stateless ASGI service (Linux containers or Windows dev machines)

**Project Type**: Web application (backend API + SPA frontend)

**Performance Goals**: Roster/profile reads feel instant (<1s perceived, per SC-003); provisioning a team + 4 users in under 5 minutes of user interaction (SC-001)

**Constraints**: Sessions MUST be revocable server-side (FR-011/FR-020) and
state MUST NOT live in-process (Constitution V); passwords never returned or
logged (FR-019); role checks on every endpoint (FR-012)

**Scale/Scope**: Internal org tool: ~50–200 users, ~10 teams, 3 roles. Small
surface: ~14 API endpoints, ~8 admin/leader/member screens.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | Principle | Gate Question | Status |
|---|-----------|---------------|--------|
| I | Simplicity First | Is every layer/dependency justified by a current requirement? | PASS — two apps (backend, frontend), one service layer, no repository pattern, no caching layer, no message queue. Frontend deps limited to those in the stack. |
| II | Type Safety Everywhere | Pydantic v2 schemas + SQLAlchemy 2.0 typed models + strict mypy/TS; single source of truth for types? | PASS — OpenAPI schema is the type source of truth; frontend types generated from it (research.md D3). |
| III | Test-First | Test framework chosen; every FR will have a failing-test-first cycle; integration tests cover happy + error path per endpoint? | PASS — pytest/pytest-asyncio per constitution; Vitest for frontend; contract tests per endpoint in contracts/api.md. |
| IV | Clean API Contract | Frontend talks only through the HTTP API; OpenAPI kept in sync; no internals leak? | PASS — contracts/api.md defines the full contract; no direct DB access from frontend possible. |
| V | Async & Scalable | All I/O async; schema changes via Alembic only; no in-process state? | PASS — async endpoints + async sessions throughout; sessions and login-attempt state stored in MySQL, not process memory (research.md D1, D6). |
| VI | Transparent Data Flow | Single readable path per feature? | PASS — router → service function → SQLAlchemy model → Pydantic response schema; no indirection beyond this. |
| VII | AI-Assisted Decisions | Does the feature include AI-generated recommendations? | N/A — no AI in this feature. Skill profiles only store data future matching will consume. |

**Post-design re-check (Phase 1)**: PASS — data-model.md and contracts add no
violations; every endpoint in contracts/api.md declares its required role
(enforcing FR-012) and session-auth dependency (FR-018).

## Project Structure

### Documentation (this feature)

```text
specs/001-user-team-management/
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
│   ├── versions/            # Generated migrations (one per schema change)
│   └── env.py
├── app/
│   ├── api/                 # Routers (thin: auth parsing, status codes, schema wiring)
│   │   ├── auth.py          # POST /api/auth/login, logout; GET /api/auth/me
│   │   ├── teams.py         # Team CRUD + deactivate/reactivate + leader assignment
│   │   ├── users.py         # User CRUD by admin
│   │   ├── members.py       # GET team roster (leader/admin)
│   │   └── skill_profiles.py# GET/PUT /api/me/skill-profile (Support team only)
│   ├── core/
│   │   ├── config.py        # Pydantic Settings (env-driven; secrets not committed)
│   │   ├── security.py      # Password hashing (argon2id), session token handling
│   │   └── dependencies.py  # get_db, require_role(...) FastAPI dependencies
│   ├── models/              # SQLAlchemy 2.0 typed models (User, Team, SkillProfile, Session, LoginAttempt)
│   ├── schemas/             # Pydantic v2 request/response schemas
│   ├── services/            # Business rules (leader uniqueness, last-admin guard, deactivation cascades)
│   └── main.py              # FastAPI app factory, router registration, OpenAPI
├── scripts/
│   └── create_initial_admin.py  # Bootstrap first Super Admin (env-driven)
├── alembic.ini
├── pyproject.toml
└── tests/
    ├── unit/                # Service-level rules (FR-004, FR-005, FR-010, FR-016…)
    ├── integration/         # API contract tests per endpoint (happy + error path)
    └── conftest.py          # Async test DB (transaction-rollback fixtures)

frontend/
├── src/
│   ├── api/                 # Generated OpenAPI types (openapi-typescript) + openapi-fetch client
│   ├── auth/                # Login page, session context, route guards (convenience only — server enforces)
│   ├── features/
│   │   ├── teams/           # Admin team management screens
│   │   ├── users/           # Admin user management screens
│   │   ├── roster/          # Leader read-only roster view
│   │   └── skill-profile/   # Support member profile form
│   ├── components/          # Shared UI (layout, table, form controls)
│   └── main.tsx
├── index.html
├── vite.config.ts
├── tailwind.config.js
└── tsconfig.json            # strict: true
```

**Structure Decision**: Web-application layout (Option 2) — `backend/` and
`frontend/` as independent apps. Backend follows router → service → model
layering (Constitution VI) with FastAPI dependencies providing DB session and
role guards (FR-012). Frontend generates its API types from the backend's
OpenAPI schema (Constitution II/IV), manages server state exclusively with
TanStack Query, and styles with Tailwind per the stack requirements. No
monorepo tooling — two simple apps, per Constitution I.

## Complexity Tracking

> No Constitution violations to justify — table intentionally empty.

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| — | — | — |
