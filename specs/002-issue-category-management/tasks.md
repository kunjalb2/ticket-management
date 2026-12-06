# Tasks: Issue Category Management

**Input**: Design documents from `/specs/002-issue-category-management/`

**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/api.md, quickstart.md

**Tests**: Included. The constitution (Principle III) mandates test-first
development — failing tests are written before each implementation task and
verified to fail for the right reason. Integration tests cover every endpoint's
happy path plus at least one error path.

**Organization**: Tasks are grouped by user story to enable independent
implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

- Web app (matches the existing 001 codebase): `backend/app/…`, `backend/tests/…`, `frontend/src/…`
- Auth, roles, DB session, and test fixtures already exist from 001 — this feature adds only category code.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Confirm the 001 baseline this feature builds on is green before adding anything.

- [X] T001 Verify 001 baseline passes before any changes: from `backend/` run `pytest` and `mypy app`; from `frontend/` run `npm run test` and `npx tsc --noEmit` — all must be green (fix nothing here; any red means stop and repair 001 first)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: The Category entity, its table, and its schemas — every user story depends on these.

**⚠ CRITICAL**: No user story work can begin until this phase is complete.

- [X] T002 [P] Create the `Category` SQLAlchemy 2.0 model in `backend/app/models/category.py`: table `categories`; `id` BIGINT PK autoincrement; `name` VARCHAR(80) not null **unique** (uniqueness spans active AND deactivated rows — FR-004/FR-010, data-model.md); `description` VARCHAR(500) nullable; `needs_approval` BOOLEAN not null default false (FR-005); `is_active` BOOLEAN not null default true (soft deactivation, never delete — FR-008, research D1); inherit `TimestampMixin` + `Base` exactly like `backend/app/models/team.py`
- [X] T003 Create Alembic migration `0002_create_categories.py` in `backend/alembic/versions/` with `down_revision` → `0001_initial`: upgrade creates `categories` per data-model.md; downgrade drops it; verify `alembic upgrade head` then `alembic downgrade -1` then `upgrade head` all succeed (depends on T002)
- [X] T004 [P] Write FAILING unit tests for category schemas in `backend/tests/unit/test_category_schemas.py`: `name` "  Bug  " is trimmed to "Bug" on validation; blank-after-trim name rejected; description >500 chars rejected; `CategoryUpdate.needs_approval` accepts explicit `false` and `None` (absent) as distinct values (FR-007, research D3) — verify they fail with ModuleNotFoundError/ImportError (depends on nothing; run before T005)
- [X] T005 Create Pydantic v2 schemas in `backend/app/schemas/category.py`: `CategoryCreate` (name: 1–80 chars after trim via field validator, description ≤500 optional, needs_approval: bool = False), `CategoryUpdate` (all fields optional; needs_approval: bool | None = None — None means unchanged), `CategoryOut` (id, name, description, needs_approval, is_active); make T004 pass (depends on T004)

**Checkpoint**: `pytest backend/tests/unit/test_category_schemas.py` green; migration upgrades/downgrades cleanly. Story implementation can begin.

---

## Phase 3: User Story 1 — Super Admin creates and edits issue categories (Priority: P1) 🎯 MVP

**Goal**: Super Admin creates categories (name, optional description, Needs Approval flag defaulting to false) and edits name/description/flag; duplicate names rejected case/whitespace-insensitively.

**Independent Test**: As Super Admin, create "Bug" (flag true), edit its description and flip its flag; attempt "  bug  " → 409; attempt blank name → 422. Delivers the category catalog without US2/US3.

### Tests for User Story 1 (write FIRST, observe FAIL)

- [X] T006 [P] [US1] Write FAILING unit tests for create/update rules in `backend/tests/unit/test_category_service.py`: create with no flag → needs_approval is False (FR-005); create with explicit flag → stored verbatim; create "  X  " then create "x" → 409 (trim+case-insensitive, FR-004); update name/description/flag applies only provided fields; update sending `needs_approval=False` explicitly sets False while omitted field leaves it unchanged (FR-007, research D3); rename to another category's held name → 409 — verify all fail (ImportError: module missing)
- [X] T007 [P] [US1] Write FAILING integration tests in `backend/tests/integration/test_categories.py`: POST `/api/categories` as super_admin → 201 + `is_active: true`; POST duplicate (different case/whitespace) → 409; POST blank name → 422; PATCH `/api/categories/{id}` partial update → 200 with only-sent fields changed; PATCH rename conflict → 409; POST/PATCH as team_leader and team_member → 403; unauthenticated → 401 (contracts/api.md role matrix)

### Implementation for User Story 1

- [X] T008 [US1] Implement `create_category` and `update_category` in `backend/app/services/category_service.py`: trim-aware 409 duplicate checks (query by normalized name; let the DB unique index be the backstop), apply only non-None `CategoryUpdate` fields, raise 409/404 with the detail strings from contracts/api.md; make T006 pass (depends on T002, T005)
- [X] T009 [US1] Implement router `backend/app/api/categories.py` (prefix `/api/categories`, tag `categories`) with `POST ""` (201, super_admin via `Depends(require_role(UserRole.super_admin))`) and `PATCH "/{category_id}"` (200, super_admin), returning `CategoryOut` — mirror `backend/app/api/teams.py` structure; make T007 pass (depends on T008)
- [X] T010 [US1] Register the categories router in `backend/app/main.py` (`app.include_router(categories.router)`) (depends on T009)
- [X] T011 [P] [US1] Write FAILING frontend tests in `frontend/src/features/categories/CategoriesPage.test.tsx`: Super Admin sees the create form, submits name + description + flag checkbox, sees the new category in the list; duplicate-name submission surfaces the 409 error message; non-admin role sees no form (depends on nothing)
- [X] T012 [US1] Implement `frontend/src/features/categories/CategoriesPage.tsx` (TanStack Query mutations, Tailwind, mirroring `frontend/src/features/teams/TeamsPage.tsx`), add its route/nav entry in `frontend/src/App.tsx`, and regenerate typed API client (`npm run generate-api` against the running backend); make T011 pass (depends on T010, T011)

**Checkpoint**: Super Admin can create and edit categories through the UI and API; duplicates rejected; US1 testable independently — MVP possible.

---

## Phase 4: User Story 2 — Approval setting retrievable by ID; active list for staff (Priority: P1)

**Goal**: Any signed-in user reads the active category list; any category resolves by ID (flag included) — the read path the future ticket workflow consumes.

**Independent Test**: GET `/api/categories/{bug_id}` → `needs_approval: true`; GET for a false-flag category → false; unknown ID → 404; staff list shows active only.

### Tests for User Story 2 (write FIRST, observe FAIL)

- [X] T013 [P] [US2] Write FAILING integration tests in `backend/tests/integration/test_categories.py` (extend): GET `/api/categories` as team_member/team_leader → 200 active-only list (FR-011); GET with `include_inactive=true` as non-admin → 403, as super_admin → 200 full list (research D4); GET `/api/categories/{id}` returns exact saved `needs_approval` for a true-flag and a false-flag category (SC-002); GET unknown ID → 404; all GETs unauthenticated → 401 (depends on T007 existing in the same file)

### Implementation for User Story 2

- [X] T014 [US2] Implement `get_category` (404 on missing) and `list_categories` (active-only or all per flag, ordered by name) in `backend/app/services/category_service.py` (depends on T008)
- [X] T015 [US2] Add `GET ""` (any authenticated user via `Depends(get_current_user)`; `include_inactive` query gated to super_admin → 403 otherwise) and `GET "/{category_id}"` (any authenticated user, resolves inactive rows — FR-008) to `backend/app/api/categories.py`; make T013 pass (depends on T013, T014)
- [X] T016 [US2] Extend `frontend/src/features/categories/CategoriesPage.tsx` so every signed-in role sees the active list read-only (name, description, approval-flag badge) and only super_admin sees the inactive toggle; update `CategoriesPage.test.tsx` first (failing) for the staff read-only view (depends on T012, T015)

**Checkpoint**: US1 + US2 both work independently: catalog manageable by admin, flag retrievable by ID for any signed-in user — the success criterion's retrieval path is live.

---

## Phase 5: User Story 3 — Deactivate/reactivate without breaking history (Priority: P2)

**Goal**: Super Admin deactivates/reactivates categories idempotently; deactivated rows stay resolvable by ID forever and reserve their names.

**Independent Test**: Deactivate "Bug" → gone from staff list, GET by ID still returns original name+flag with `is_active: false`; create another "Bug" → 409; reactivate → active again unchanged.

### Tests for User Story 3 (write FIRST, observe FAIL)

- [X] T017 [P] [US3] Write FAILING integration tests in `backend/tests/integration/test_categories.py` (extend): POST `/{id}/deactivate` → 200 `is_active: false`, staff list no longer contains it (FR-009), GET by ID still resolves name + `needs_approval` unchanged (FR-008, SC-003); deactivate again → 200 no change (idempotent, research D7); reactivate → 200 active with pre-deactivation values; reactivate active category → 200 no change; POST create with a deactivated category's name → 409 (FR-010); PATCH rename to a deactivated category's name → 409 (FR-004); deactivate/reactivate as non-admin → 403; unknown ID → 404

### Implementation for User Story 3

- [X] T018 [US3] Implement `set_active` (idempotent flag flip) in `backend/app/services/category_service.py` (depends on T014)
- [X] T019 [US3] Add `POST "/{category_id}/deactivate"` and `POST "/{category_id}/reactivate"` (super_admin, 200 `CategoryOut`) to `backend/app/api/categories.py`; make T017 pass (depends on T017, T018)
- [X] T020 [US3] Add deactivate/reactivate controls (admin-only) to `frontend/src/features/categories/CategoriesPage.tsx` including the super_admin `include_inactive` listing so deactivated rows are visible and reactivatable; update `CategoriesPage.test.tsx` first (failing) for the toggle + controls (depends on T016, T019)

**Checkpoint**: All three user stories independently functional — full lifecycle (create → edit → deactivate → reactivate) works with history preserved.

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Cross-story gates and final validation.

- [X] T021 Extend the role matrix in `backend/tests/integration/test_role_matrix.py` with every `/api/categories` endpoint from contracts/api.md (each role × each endpoint, matching the matrix table) — single task to avoid same-file conflicts across stories (depends on T015, T019)
- [X] T022 Run the full quality gates per quickstart.md: `cd backend && pytest && mypy app`; `cd frontend && npm run test && npx tsc --noEmit`; `alembic downgrade base && alembic upgrade head`; then execute quickstart.md Scenarios 1–4 manually (depends on T021)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: no dependencies — start immediately
- **Foundational (Phase 2)**: depends on Setup; BLOCKS all user stories (T002–T005)
- **US1 (Phase 3)**: depends on Foundational
- **US2 (Phase 4)**: depends on US1's service/router existing (T008–T009) — its GET endpoints extend the same router; backend parts do not depend on US1's frontend tasks (T011–T012)
- **US3 (Phase 5)**: depends on US2's `get_category`/`list_categories` (T014) for history assertions; extends the same router
- **Polish (Phase 6)**: depends on all user stories complete

### Within Each User Story

- Tests written and observed FAILING before implementation (Constitution III)
- Service before endpoints; endpoints before frontend
- Frontend test before frontend implementation

### Parallel Opportunities

- T002, T004 (foundational: model + failing schema tests) run in parallel
- T006, T007 (US1 unit + integration tests) run in parallel
- T011 (US1 frontend tests) runs parallel to all backend US1 tasks
- T013, T017 (story integration-test batches) each parallel within their phase
- US1 frontend (T011–T012) can proceed in parallel with US2 backend (T013–T015)

---

## Implementation Strategy

### MVP First (US1 only)

1. Phase 1 → Phase 2 (foundation)
2. Phase 3 (US1): create + edit categories end-to-end
3. **STOP and VALIDATE**: Super Admin builds the five-category catalog with mixed flags (quickstart Scenario 1) — the feature's core success criterion minus retrieval is demonstrable

### Incremental Delivery

1. Foundation → US1 (catalog management) → validate
2. US2 (retrieval by ID + staff list) → validate with quickstart Scenario 2 — success criterion now fully met
3. US3 (soft deactivation + history) → validate with Scenario 3
4. Polish: role matrix + full gates (T021–T022)

### Parallel Team Strategy

- Backend dev: T002→T003→T008→T009→T010→T014→T015→T018→T019
- Frontend dev (after T010): T011→T012→T016→T020
- Test author: T004/T006/T007/T013/T017 ahead of each implementation step

---

## Notes

- [P] tasks = different files, no dependencies
- [Story] label maps task to a spec.md user story for traceability
- All mutation endpoints rely on 001's `require_role(UserRole.super_admin)` — do not invent a new enforcement path (research D5)
- The by-ID GET serving inactive categories to staff is intentional (FR-008) — do not "fix" it to active-only
- Never add a DELETE for categories; `is_active` is the only removal mechanism (FR-008, research D1)
- Verify tests fail for the right reason before implementing; commit after each task or logical group
- Stop at any checkpoint to validate the story independently
