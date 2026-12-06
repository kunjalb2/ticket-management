# Implementation Plan: Skill Profile Management

**Branch**: `007-skill-profile-management` | **Date**: 2026-11-01 | **Spec**: [spec.md](file:///C:/Learning/Extra/ticket-management/specs/007-skill-profile-management/spec.md)

**Input**: Feature specification from `/specs/007-skill-profile-management/spec.md`

## Summary

Complete skill profile management across backend and frontend, enabling any user to maintain their skill tags (with optional proficiency ratings) and personal bio, permitting delegated management by Team Leaders (for their team members) and Super Admins (for all users), recording an immutable audit log for every change, rendering real-time compact skill previews and modal editors in the UI, and feeding unified skill profiles directly into the automated AI ticket assignment engine.

## Technical Context

**Language/Version**: Python 3.12 (backend), TypeScript 5.x / React 18 (frontend)

**Primary Dependencies**:
- Backend: FastAPI, SQLAlchemy 2.0 (async), Pydantic v2, Alembic
- Frontend: React Router, TanStack Query, Tailwind CSS, Lucide React

**Storage**: MySQL 8.0 (JSON column in `skill_profiles`, relational `user_history` table)

**Testing**: pytest + pytest-asyncio (backend), Vitest + React Testing Library (frontend)

**Target Platform**: Modern web browsers (Chrome, Edge, Firefox, Safari) + Linux/Windows containerized backend

**Project Type**: Full-stack web application (FastAPI backend + Vite/React frontend)

**Performance Goals**:
- Profile save API response time < 150ms
- Immediate UI tag preview update < 1s (via TanStack Query cache invalidation)
- Candidate profile query in AI assignment background task < 50ms

**Constraints**:
- Strict modal workflow for editing per Constitution Principle IX (no inline editing in list rows)
- Strictly scoped permissions (self, Team Leader for led members, Super Admin for all; 403 Forbidden for others)
- Strict type safety with zero `any` suppressions (backend mypy, frontend `tsc --noEmit`)

**Scale/Scope**:
- Organizational users (hundreds to thousands of users, 0..50 skills per profile, bio <= 5,000 characters)

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle / Gate | Assessment | Status |
| :--- | :--- | :---: |
| **I. Simplicity First** | Reuses existing `skill_profiles` table, models structured skills within standard JSON column, and mirrors established `TicketHistory` design for `UserHistory`. No unneeded dependencies or extra abstractions. | PASSED |
| **II. Type Safety Everywhere** | Backend uses Pydantic v2 models and typed SQLAlchemy mapped columns with strict mypy compliance. Frontend uses TypeScript with strict mode and shared API schemas. | PASSED |
| **III. Test-First Development** | Failing tests will precede implementation for backend permission checks, profile upserts, audit logging, and AI candidate formatting, as well as frontend modal editing. | PASSED |
| **IV. Clean API Contract Between Layers** | FastAPI OpenAPI endpoints (`/api/me/skill-profile`, `/api/users/{user_id}/skill-profile`, `/api/users/{user_id}/history`) define the contract. Types in frontend are synchronized directly. | PASSED |
| **V. Async by Default, Scalable by Design** | All backend I/O uses async sessions and async FastAPI endpoints. Schema changes go through Alembic migration `0005`. | PASSED |
| **VI. Simple, Transparent Data Flow** | Request validation → `skill_profile_service` authorization & persistence → SQLAlchemy model → `SkillProfileOut` response. | PASSED |
| **VII. AI Decisions Require Human Override** | AI ticket assignment matching consumes the unified skill data but remains advisory with mandatory human review/override. | PASSED |
| **VIII. Routed, Refresh-Safe Pages** | `/profile`, `/users`, `/roster`, and entity detail views are routed via React Router with URL persistence. | PASSED |
| **IX. Dedicated Create/Edit Flows** | Skill management is implemented strictly within modal dialogs (`UserFormModal` and `SkillManagementModal`); list rows remain dedicated to browsing. | PASSED |

## Project Structure

### Documentation (this feature)

```text
specs/007-skill-profile-management/
├── spec.md              # Feature specification
├── plan.md              # Implementation plan (this file)
├── research.md          # Phase 0 architectural research & decisions
├── data-model.md        # Phase 1 data models & entity specifications
├── contracts/           # Phase 1 HTTP API contracts
│   └── api.md
├── quickstart.md        # Phase 1 end-to-end validation scenarios
├── checklists/          # Quality & completion checklists
│   └── requirements.md
└── tasks.md             # Phase 2 task execution breakdown (/speckit-tasks)
```

### Source Code Layout

```text
backend/
├── alembic/versions/
│   └── 0005_user_skill_profiles_and_audit.py   # Migration for user_history and schema adjustments
├── app/
│   ├── api/
│   │   ├── skill_profiles.py                   # /api/me/skill-profile and /api/users/{user_id}/skill-profile
│   │   └── users.py                            # /api/users extended with skills preview & /history endpoint
│   ├── models/
│   │   ├── skill_profile.py                    # Updated SkillProfile model
│   │   ├── user_history.py                     # New UserHistory audit model
│   │   └── user.py                             # User model relationships
│   ├── schemas/
│   │   ├── skill_profile.py                    # SkillItem, SkillProfileIn, SkillProfileOut
│   │   ├── user_history.py                     # UserHistoryItemOut
│   │   └── user.py                             # UserPublic updated with skills preview
│   └── services/
│       ├── skill_profile_service.py            # Unified permissions, get, upsert, audit logging
│       └── ai_assignment_service.py            # Enriched candidate profile skills extraction
└── tests/
    ├── integration/
    │   ├── test_skill_profile_api.py           # API endpoints & permission matrix tests
    │   └── test_user_history_api.py            # User history audit logging tests
    └── unit/
        ├── test_skill_profile_service.py       # Validation, duplicates, scope rules tests
        └── test_ai_assignment_candidates.py    # OpenAI prompt candidate extraction tests

frontend/
├── src/
│   ├── api/
│   │   ├── client.ts                           # Typed API client bindings & SkillProfile interfaces
│   │   └── schema.d.ts                         # OpenAPI generated interfaces
│   ├── features/
│   │   ├── skill-profile/
│   │   │   ├── SkillManagementModal.tsx        # Quick-access modal for users/roster list
│   │   │   ├── SkillManagementModal.test.tsx
│   │   │   ├── SkillProfilePage.tsx            # Self-service profile page for any authenticated user
│   │   │   └── SkillProfilePage.test.tsx
│   │   ├── users/
│   │   │   ├── UserFormModal.tsx               # Extended Edit User modal with Skills & Bio section
│   │   │   ├── UserFormModal.test.tsx
│   │   │   ├── UsersPage.tsx                   # Compact skill tag badges & "Manage Skills" action
│   │   │   ├── UsersPage.test.tsx
│   │   │   └── UserDetailPage.tsx              # Full skill list, proficiencies, and bio display
│   │   └── roster/
│   │       ├── TeamRosterPage.tsx              # "Manage Skills" quick-action for team leaders
│   │       └── TeamRosterPage.test.tsx
│   └── routes.tsx                              # Ensure /profile route is open to any authenticated user
```

**Structure Decision**: Standard web application with distinct `backend/` (FastAPI) and `frontend/` (Vite/React) directories adhering to constitutional layer separation.

## Complexity Tracking

> **No Constitution violations identified. Design conforms strictly to all Core Principles (I–IX).**

| Violation | Why Needed | Simpler Alternative Rejected Because |
| :--- | :--- | :--- |
| *None* | N/A | N/A |
