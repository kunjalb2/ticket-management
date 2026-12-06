# Tasks: User & Team Management

**Input**: Design documents from `/specs/001-user-team-management/`

**Prerequisites**: plan.md ✅, spec.md ✅ (clarified 2026-10-30: multi-leader), research.md ✅, data-model.md ✅, contracts/api.md ✅

**Tests**: INCLUDED — Constitution III makes test-first development
non-negotiable. Each story's test tasks come FIRST in that story's phase and
MUST be written and observed to FAIL before their implementation tasks.
`contracts/api.md` defines the per-endpoint contract test matrix (happy path +
highest-impact error + role sweep).

**Organization**: Tasks grouped by user story (US1 teams → US2 users → US3
roster → US4 skill profile). Authentication/authorization is Phase 2
foundational because every story depends on it (FR-018).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (US1–US4)
- All backend paths relative to `backend/`, frontend paths to `frontend/`

## Path Conventions

- Backend: `backend/app/{api,core,models,schemas,services}/`, `backend/tests/{unit,integration}/`
- Frontend: `frontend/src/{api,auth,features/{teams,users,roster,skill-profile},components}/`

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Initialize both apps, tooling, and quality gates (Constitution
II: strict type checks; III: test runners present from the start)

- [x] T001 [P] Initialize backend project: create `backend/pyproject.toml`
  (Python 3.12) with dependencies fastapi, uvicorn, sqlalchemy[asyncio]>=2.0,
  alembic, asyncmy, pydantic>=2, pydantic-settings, argon2-cffi; dev
  dependencies pytest, pytest-asyncio, httpx, mypy (strict mode configured
  for `app/`); create package skeleton `backend/app/{api,core,models,schemas,services}/__init__.py`
  and `backend/tests/{unit,integration}/conftest.py` (empty for now)
- [x] T002 [P] Initialize frontend project: scaffold Vite React-TS app in
  `frontend/` with TypeScript `"strict": true` in `frontend/tsconfig.json`,
  Tailwind CSS configured, dependencies @tanstack/react-query v5 and
  openapi-fetch, devDependencies openapi-typescript, vitest,
  @testing-library/react, jsdom; add `test` script to `frontend/package.json`
- [x] T003 [P] Create FastAPI application factory `backend/app/main.py`
  (title "Ticket Management API", `/api` router prefix, global exception
  handler returning `{ "detail": string }` shape per contracts/api.md
  conventions, `/openapi.json` enabled)
- [x] T004 [P] Add pytest config in `backend/pyproject.toml` (asyncio mode
  auto, testpaths tests/) and a `backend/tests/conftest.py` fixture plan:
  async MySQL test database, per-test transaction rollback, httpx
  AsyncClient bound to the app

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Authentication, authorization, data layer — no user story can
start until complete (FR-018 blocks everything)

**⚠ CRITICAL**: No user story work can begin until this phase is complete

### Tests for Foundational (write FIRST, observe FAIL)

- [x] T005 [P] Write contract tests for auth endpoints in
  `backend/tests/integration/test_auth.py`: login happy path 200 + session
  cookie set; wrong password → 401 `{"detail": "Invalid email or password"}`
  (no user-existence leak, FR-018); 6th failed attempt within window → 429
  with retry window (FR-020, research D4); successful login clears failed
  attempts; `GET /api/auth/me` unauthenticated → 401; logout 204 then `me` →
  401; deactivated user's session rejected on next request (FR-011)
- [x] T006 [P] Write unit tests for security primitives in
  `backend/tests/unit/test_security.py`: argon2id round-trip hash/verify;
  wrong password fails; token is random 32-byte urlsafe; token_hash is
  SHA-256 and never stores the raw token (FR-019)

### Implementation

- [x] T007 Implement typed settings `backend/app/core/config.py` (Pydantic
  Settings, env-only: DATABASE_URL, session TTL default 7 days, lockout
  defaults 5 attempts / 15 minutes — research D1/D4; secrets never committed)
- [x] T008 Implement async DB engine + `get_db` dependency in
  `backend/app/core/database.py` (`mysql+asyncmy://`, session-per-request)
- [x] T009 [P] Create SQLAlchemy 2.0 typed model `backend/app/models/user.py`:
  full_name VARCHAR(120) non-null, email VARCHAR(255) non-null UNIQUE,
  password_hash VARCHAR(255) non-null (never serialized), role
  ENUM('super_admin','team_leader','team_member'), team_id FK→teams.id
  nullable (required for leader/member, null for super_admin per FR-009),
  is_active BOOLEAN default true, created_at/updated_at UTC
- [x] T010 [P] Create `backend/app/models/team.py`: name VARCHAR(80)
  non-null UNIQUE (case-insensitive), description VARCHAR(500) nullable,
  is_active BOOLEAN default true, created_at/updated_at UTC (FR-001)
- [x] T011 [P] Create `backend/app/models/team_leader.py`: junction table,
  composite PK (team_id FK→teams.id, user_id FK→users.id), created_at —
  many-to-many leadership per clarified spec (FR-004/FR-005, research D9)
- [x] T012 [P] Create `backend/app/models/skill_profile.py`: user_id
  FK→users.id non-null UNIQUE, skills JSON non-null (≥1 non-empty tag, ≤20 —
  enforced at schema edge), years_experience SMALLINT 0–50, bio TEXT ≤5000,
  created_at/updated_at (FR-015/FR-017)
- [x] T013 [P] Create `backend/app/models/session.py` (user_id FK,
  token_hash VARCHAR(64) UNIQUE, expires_at, created_at) and
  `backend/app/models/login_attempt.py` (email indexed, attempted_at
  indexed) per data-model.md / research D1/D4
- [x] T014 Configure Alembic (`backend/alembic.ini`, `backend/alembic/env.py`
  wired to async engine + models metadata) and generate initial migration
  `backend/alembic/versions/0001_initial.py` covering all five tables +
  indexes/FKs exactly per data-model.md DDL summary; verify
  `alembic upgrade head` then `alembic downgrade base` then `upgrade head`
  (quality gate 3)
- [x] T015 Implement `backend/app/core/security.py`: hash_password /
  verify_password (argon2id, research D2), generate_session_token
  (32-byte urlsafe random), hash_session_token (SHA-256 hex)
- [x] T016 Implement `backend/app/core/dependencies.py`: `get_current_user`
  (read session cookie → token_hash lookup → reject expired sessions and
  inactive users) and `require_role(*roles)` factory returning 403
  `{detail}` for wrong role and 401 for no session — FR-012's single
  enforcement point (research D8)
- [x] T017 Implement auth service `backend/app/services/auth_service.py`:
  login (verify credentials; on failure record LoginAttempt and count per
  email within lockout window → 429 once ≥5, generic 401 otherwise;
  success deletes pending attempts and creates Session row), logout
  (delete session), `me`
- [x] T018 Create Pydantic v2 schemas `backend/app/schemas/user.py`
  (UserPublic: id/full_name/email/role/team/is_active — never password,
  FR-019) and `backend/app/schemas/auth.py` (LoginRequest), then implement
  `backend/app/api/auth.py` router: POST /api/auth/login (sets
  HttpOnly/Secure/SameSite=Lax cookie), POST /api/auth/logout (204),
  GET /api/auth/me; register router in `backend/app/main.py`
- [x] T019 Implement bootstrap script `backend/scripts/create_initial_admin.py`
  (env-driven full name/email/password, argon2id hash, refuses to run if an
  active super_admin exists — research D5)
- [x] T020 [P] Frontend API layer: `frontend/src/api/schema.ts` generated
  from backend `/openapi.json` via openapi-typescript (add `generate-api`
  npm script), `frontend/src/api/client.ts` openapi-fetch instance with
  `credentials: "include"` (research D3)
- [x] T021 Frontend auth: `frontend/src/auth/AuthContext.tsx` (session
  state via `GET /api/auth/me`, login/logout actions), login page
  `frontend/src/auth/LoginPage.tsx` (Tailwind form, generic error message),
  route guard `frontend/src/auth/RequireAuth.tsx`; wire TanStack Query
  provider in `frontend/src/main.tsx`

**Checkpoint**: Fresh DB + `alembic upgrade head` + bootstrap script →
sign-in works from the frontend; auth contract tests green. User stories can
now begin.

---

## Phase 3: User Story 1 — Super Admin provisions teams (Priority: P1) 🎯 MVP

**Goal**: Super Admin creates/edits/deactivates teams and manages their
leaders (0..n per team, any active team_leader, multi-team leadership)

**Independent Test**: Sign in as Super Admin, create "PHP", assign two
leaders, assign one of them to lead "Java" too, edit, deactivate — all via
UI, no DB access (quickstart Scenario 1)

### Tests for User Story 1 (write FIRST, observe FAIL)

- [x] T022 [P] [US1] Unit tests for team rules in
  `backend/tests/unit/test_team_service.py`: duplicate name rejected
  (FR-001); leader add requires active user with role team_leader
  (clarified Q3); same user leading two teams succeeds (FR-005, clarified
  Q2); duplicate leader assignment rejected 409; leader removal; team
  deactivation blocks new leader/user assignments (FR-003)
- [x] T023 [P] [US1] Contract tests in
  `backend/tests/integration/test_teams.py` per contracts/api.md: full
  happy path (create→list→get→patch→leaders add/remove→deactivate→reactivate);
  role matrix — team_leader and team_member get 403 on every mutating team
  endpoint and 403 on GET /api/teams (FR-012); unauthenticated → 401

### Implementation

- [x] T024 Create Pydantic v2 schemas `backend/app/schemas/team.py`:
  TeamCreate (name 1–80, description ≤500 optional), TeamUpdate (partial),
  TeamSummary, UserSummary, Team (id/name/description/is_active/leaders:
  UserSummary[]/member_count — leaders list, clarified 2026-10-30)
- [x] T025 Implement `backend/app/services/team_service.py`: create (unique
  name → 409), edit, deactivate/reactivate (is_active flip; deactivation
  blocks new assignments per FR-003), add_leader/remove_leader (eligibility:
  active + team_leader role; leadership independent of membership; no
  min/max count; composite-PK duplicate → 409)
- [x] T026 Implement `backend/app/api/teams.py` router per contracts/api.md:
  POST /api/teams (201), GET /api/teams, GET /api/teams/{id},
  PATCH /api/teams/{id}, POST /api/teams/{id}/deactivate,
  POST /api/teams/{id}/reactivate, POST /api/teams/{id}/leaders,
  DELETE /api/teams/{id}/leaders/{user_id} — all `super_admin`-gated via
  require_role
- [x] T027 Register teams router in `backend/app/main.py`; regenerate
  `frontend/src/api/schema.ts` (contract stays in sync — quality gate 4)
- [x] T028 [P] [US1] Frontend admin teams UI
  `frontend/src/features/teams/TeamsPage.tsx` + components: list with
  status/leaders/member count, create/edit forms (TanStack Query mutations
  with cache invalidation), deactivate/reactivate actions, duplicate-name
  and eligibility errors surfaced from API `{detail}`
- [x] T029 [US1] Frontend leader management
  `frontend/src/features/teams/TeamLeaders.tsx`: add leader (picker of
  team_leader-role users), remove leader, multiple leaders displayed —
  plus component tests in `frontend/src/features/teams/TeamsPage.test.tsx`
  (renders list, submit triggers mutation)

**Checkpoint**: quickstart Scenario 1 passes end-to-end. MVP demo-ready.

---

## Phase 4: User Story 2 — Super Admin manages users (Priority: P1)

**Goal**: Create/edit/deactivate users with role + single-team assignment,
password reset, last-admin protection

**Independent Test**: Create a leader + 3 members for an existing team, move
one member to another team, deactivate one (their session dies), attempt to
deactivate the last super_admin → rejected (quickstart Scenario 5)

### Tests for User Story 2 (write FIRST, observe FAIL)

- [x] T030 [P] [US2] Unit tests in `backend/tests/unit/test_user_service.py`:
  email uniqueness → 409 (FR-007); role/team consistency — super_admin must
  have no team, leader/member must have one (FR-009); assignment to
  inactive team rejected (FR-003); deactivating/demoting the last active
  super_admin rejected (FR-010); deactivation deletes the user's sessions
  (FR-011); password reset deletes sessions (FR-020)
- [x] T031 [P] [US2] Contract tests in
  `backend/tests/integration/test_users.py`: create→get→list(filters)→patch
  happy paths; duplicate email 409; last-admin guard 422; role matrix —
  team_leader/team_member get 403 on all user endpoints; deactivated user's
  in-flight session fails next request (SC-005)

### Implementation

- [x] T032 Create schemas `backend/app/schemas/user.py` additions:
  UserCreate (full_name 1–120, email valid+normalized lowercase, password
  min 10 chars, role enum, team_id required for leader/member and forbidden
  for super_admin), UserUpdate (partial incl. is_active), MemberPublic
- [x] T033 Implement `backend/app/services/user_service.py`: create (409
  duplicate email, consistency + inactive-team checks, argon2id hash),
  edit (same guards; last-admin guard for is_active=false and role
  changes away from super_admin — FR-010), deactivate (deletes sessions),
  reset_password (re-hash + delete sessions — FR-020)
- [x] T034 Implement `backend/app/api/users.py` per contracts/api.md:
  POST /api/users (201), GET /api/users (?team_id&role&include_inactive),
  GET /api/users/{id}, PATCH /api/users/{id}, POST /api/users/{id}/reset-password
  (204) — all `super_admin`-gated; register in `backend/app/main.py`
- [x] T035 [US2] Frontend admin users UI
  `frontend/src/features/users/UsersPage.tsx` + UserForm: list with
  team/role/status filters, create/edit (role select drives team picker
  visibility), deactivate/reactivate, reset-password dialog — component
  tests in `frontend/src/features/users/UsersPage.test.tsx`

**Checkpoint**: quickstart Scenarios 1+2 provisioning path passes; US1+US2
both green.

---

## Phase 5: User Story 3 — Team Leader rosters (Priority: P2)

**Goal**: Leaders view read-only rosters of exactly the teams they lead
(may be several, may not be a member)

**Independent Test**: Leader of two teams opens both rosters; denied a third
team; non-member leader sees members without themselves listed; mutations
rejected (quickstart Scenario 3)

### Tests for User Story 3 (write FIRST, observe FAIL)

- [x] T036 [P] [US3] Contract tests in
  `backend/tests/integration/test_members.py`: super_admin reads any team's
  roster (200); leader reads a team they lead (200, MemberPublic[] shape);
  leader leading two teams reads both; leader denied a team they do NOT
  lead (403 — FR-014); leader's roster lists members only, excluding a
  non-member leader (US3 clarified); team_member → 403; mutation attempts
  (any role) on roster → 405/403 no membership changes; leader removed via
  US1 endpoint loses access on next request (FR-013/FR-014)

### Implementation

- [x] T037 Implement roster endpoint `backend/app/api/members.py`:
  GET /api/teams/{team_id}/members — super_admin OR
  require_role("team_leader") + service check of a team_leaders row for
  (caller, team); returns MemberPublic[] (members only); register in
  `backend/app/main.py`
- [x] T038 [US3] Frontend roster `frontend/src/features/roster/TeamRosterPage.tsx`:
  for team_leader — list of teams they lead with switcher (from
  `/api/auth/me` + teams they lead), read-only member table; for
  super_admin — any team via picker; component tests in
  `frontend/src/features/roster/TeamRosterPage.test.tsx`

**Checkpoint**: quickstart Scenario 3 passes.

---

## Phase 6: User Story 4 — Support skill profile (Priority: P2)

**Goal**: Support Team members create/update their own profile (tags, years,
bio); everyone else denied

**Independent Test**: Support member saves profile, re-login shows identical
values; empty skills rejected; non-Support member gets 403 (quickstart
Scenario 4)

### Tests for User Story 4 (write FIRST, observe FAIL)

- [x] T039 [P] [US4] Contract tests in
  `backend/tests/integration/test_skill_profiles.py`: Support member PUT
  creates then updates (create-or-update, FR-017; values round-trip
  exactly — SC-004); empty skills array → 422 with "at least one skill tag"
  (spec US4); years_experience outside 0–50 → 422; GET before creation →
  404; team_member of non-Support team → 403 (FR-016); Support member
  moved to another team → 403 (frozen profile, spec edge case); moved back
  → values intact; super_admin/team_leader of non-Support team → 403

### Implementation

- [x] T040 Create schema `backend/app/schemas/skill_profile.py`
  (skills: list[str] 1–20 non-empty tags, years_experience: int 0–50,
  bio ≤5000, updated_at) and implement
  `backend/app/services/skill_profile_service.py`: Support-team gate
  (caller's role in team_member/team_leader AND caller.team is the Support
  team — team identified by name "Support"), get-or-404, create-or-update
- [x] T041 Implement `backend/app/api/skill_profiles.py`:
  GET/PUT /api/me/skill-profile per contracts/api.md; register in
  `backend/app/main.py`
- [x] T042 [US4] Frontend `frontend/src/features/skill-profile/SkillProfilePage.tsx`:
  tag input (chips with add/remove), years number, bio textarea, save via
  mutation, shown only to Support members (server still enforces);
  component tests in `frontend/src/features/skill-profile/SkillProfilePage.test.tsx`

**Checkpoint**: All four stories independently functional (quickstart 1–4).

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: FR-012 global sweep, gates, docs

- [x] T043 [P] Implement the full role sweep as a parametrized test
  `backend/tests/integration/test_role_matrix.py`: iterate every endpoint in
  contracts/api.md × {unauthenticated→401, super_admin, team_leader,
  team_member} asserting allowed/denied per contract (mechanizes FR-012
  verification — SC-002)
- [x] T044 [P] Documentation: root `README.md` with setup (env vars, MySQL,
  alembic, bootstrap script, `npm run generate-api` workflow), and
  `backend/README.md`/`frontend/README.md` run instructions per quickstart.md
- [x] T045 Type-quality gates: `mypy app` clean in `backend/` and
  `npx tsc --noEmit` clean in `frontend/` (Constitution II; fix findings, no
  suppressions without justification comments)
- [x] T046 Run all quickstart.md scenarios 1–5 on a fresh database; fix any
  gaps; record results in the feature PR description

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: no dependencies — T001–T004 all [P], start together
- **Foundational (Phase 2)**: depends on Phase 1. Order: tests T005–T006
  first (observe FAIL) → models T009–T013 [P] → config/db/security/dep
  chain T007→T008→T015→T016 → services/routers T017→T018 → migration T014
  (after all models) → bootstrap T019 → frontend T020–T021
- **User Stories (Phases 3–6)**: all depend on Phase 2 only — no cross-story
  dependencies. Sequential priority order US1→US2→US3→US4 recommended;
  US3/US4 can run in parallel with US2 if staffed (different files)
- **Polish (Phase 7)**: after all stories

### Within Each User Story

Tests (FAIL first) → schemas → service → router → schema regeneration →
frontend. Story complete before next priority.

### Parallel Opportunities

- Phase 1: T001–T004 simultaneously
- Phase 2: T005+T006 (tests), T009–T013 (models), T020 (frontend API layer)
- US1/US2 phases: unit + contract test tasks in parallel ([P] pairs)
- Stories US3, US4 independent of US2 — parallelizable across developers
  after Phase 2

---

## Implementation Strategy

### MVP First (US1 only)

1. Phase 1 → Phase 2 (checkpoint: sign-in works)
2. Phase 3 (US1 teams) → **STOP, validate** quickstart Scenario 1
3. Demo: full team provisioning through the UI

### Incremental Delivery

Setup+Foundation → US1 (MVP) → US2 (staff roster; SC-001 complete) → US3
(leader visibility) → US4 (skill profiles) → Polish. Each increment
demonstrable; US2 completion satisfies the spec's headline success criterion
together with US1.

### Parallel Team Strategy

After Phase 2: A → US1, B → US2, C → US3+US4. No shared files except
`backend/app/main.py` router registration (T027/T034/T037/T041) — merge
sequentially or coordinate that one-line change.

---

## Notes

- Every story's test tasks precede implementation tasks (Constitution III)
- The clarified multi-leader model (team_leaders junction, no leader_id on
  teams) is authoritative — see research.md D9 and data-model.md
- `backend/app/main.py` is the only cross-story shared file
- Commit after each task or logical group; stop at any checkpoint to
  validate the story independently
