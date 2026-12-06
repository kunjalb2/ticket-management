# Tasks: Skill Profile Management

**Input**: Design documents from `/specs/007-skill-profile-management/` (`spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/api.md`, `quickstart.md`)  
**Prerequisites**: `plan.md`, `spec.md`, `data-model.md`, `contracts/api.md`, `research.md`, `quickstart.md`  
**Tests**: Included per Constitution Principle III (Test-First Development - Non-negotiable).

## Format: `[ID] [P?] [Story] Description with file path`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: Which user story this task belongs to (`[US1]`, `[US2]`, `[US3]`, `[US4]`, `[US5]`)
- Include exact file paths in all descriptions

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Database schema migration, base data models, and shared API schemas.

- [X] T001 Create Alembic migration `backend/alembic/versions/0005_user_skill_profiles_and_audit.py` to create table `user_history` (`id` BIGINT PK auto-increment, `user_id` BIGINT FK `users.id` not null indexed, `actor_id` BIGINT FK `users.id` not null indexed, `event_type` VARCHAR(50) not null, `detail` JSON not null, `created_at` DATETIME not null server_default now() indexed) and alter `skill_profiles.years_experience` to have default 0.
- [X] T002 [P] Create `UserHistory` SQLAlchemy model in `backend/app/models/user_history.py` with typed mapped columns for `id`, `user_id`, `actor_id`, `event_type`, `detail` (JSON), and `created_at`.
- [X] T003 [P] Update `SkillProfile` model in `backend/app/models/skill_profile.py` and register `UserHistory` in `backend/app/models/__init__.py`.
- [X] T004 [P] Define schemas `SkillItem` (`name`: string 1..50 chars stripped non-empty, `proficiency`: Optional[Literal["Beginner", "Intermediate", "Expert"]]), `SkillProfileIn` (`skills`: list of `SkillItem` 0..50 items, `years_experience`: int 0..50 default 0, `bio`: string 0..5000 chars default ""), and `SkillProfileOut` in `backend/app/schemas/skill_profile.py`.
- [X] T005 [P] Define `UserHistoryItemOut` schema in `backend/app/schemas/user_history.py` and update TypeScript interface definitions for `SkillItem`, `SkillProfile`, and `UserHistoryItem` in `frontend/src/api/client.ts`.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core validation, centralized scope-based authorization, and history logging helpers that block all user stories.

- [X] T006 Implement core skill validation and normalization in `backend/app/services/skill_profile_service.py` enforcing case-insensitive duplicate tag rejection (`"Duplicate skill tag: '<tag>' is already added"`), trimming, tag length limits (1..50 chars), and polymorphic deserialization for legacy string tags.
- [X] T007 Implement centralized authorization helper `can_manage_skills(actor: User, target_user: User, db: AsyncSession) -> bool` in `backend/app/services/skill_profile_service.py` permitting self, Super Admin, and Team Leader for members of led teams via `team_leaders` table query, denying all others.
- [X] T008 Implement audit logging helper `record_profile_history(db: AsyncSession, actor: User, target_user: User, old_profile: SkillProfile | None, new_skills: list[dict], new_bio: str) -> UserHistory` in `backend/app/services/skill_profile_service.py` to calculate delta and persist `user_history` records.

**Checkpoint**: Foundation ready — User story implementation can now begin.

---

## Phase 3: User Story 1 - Self-Service Skill Profile Management (Priority: P1) 🎯 MVP

**Goal**: Authenticated user can view, add, update, and remove skills with optional proficiency levels and maintain an introductory bio on their profile.

**Independent Test**: An authenticated user navigates to `/profile`, adds 3 skill tags (e.g., "Python", "Docker", "SQL") with proficiency ratings and a short bio, clicks Save, refreshes the browser, and verifies all items persist.

### Tests for User Story 1 🧪
> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [X] T009 [P] [US1] Unit test for self-service skill profile validation, duplicate tag rejection, and empty skill/bio states in `backend/tests/unit/test_skill_profile_service.py`.
- [X] T010 [P] [US1] Integration tests for `GET /api/me/skill-profile` and `PUT /api/me/skill-profile` (happy path, empty profile, duplicate tags, validation error) in `backend/tests/integration/test_skill_profile_api.py`.
- [X] T011 [P] [US1] Component test for self-service profile page tag input, proficiency selection, and save mutation in `frontend/src/features/skill-profile/SkillProfilePage.test.tsx`.

### Implementation for User Story 1

- [X] T012 [US1] Update `get_profile` and `upsert_profile` in `backend/app/services/skill_profile_service.py` to remove the legacy `_ensure_support_member` restriction so any authenticated user can view and manage their own profile.
- [X] T013 [US1] Update `GET` and `PUT` endpoints in `backend/app/api/skill_profiles.py` to accept `SkillProfileIn` and return `SkillProfileOut`.
- [X] T014 [US1] Update `frontend/src/features/skill-profile/SkillProfilePage.tsx` with editable tag-style input chips, per-tag proficiency dropdown (`Beginner`, `Intermediate`, `Expert`), bio textarea (max 5,000 characters), duplicate rejection error alert, and explicit save button.
- [X] T015 [US1] Update `/profile` route in `frontend/src/routes.tsx` to permit all authenticated user roles (`["team_member", "team_leader", "super_admin"]`).

**Checkpoint**: User Story 1 is functional and independently testable as an MVP increment.

---

## Phase 4: User Story 2 - Delegated Skill Management for Team Leaders & Administrators (Priority: P1)

**Goal**: Team Leaders manage skills/bio for members of their own team; Super Admins manage for any user; unauthorized cross-team or peer edits blocked with 403 Forbidden.

**Independent Test**: Team Leader opens a team member's skill profile, modifies tags, and saves. User who is neither owner, nor their Team Leader, nor Super Admin attempts access and receives 403 Forbidden.

### Tests for User Story 2 🧪
> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [X] T016 [P] [US2] Unit tests for `can_manage_skills` authorization matrix (self, Team Leader of member's team, Team Leader of different team, Super Admin, standard peer) in `backend/tests/unit/test_skill_profile_permissions.py`.
- [X] T017 [P] [US2] Integration tests for `GET /api/users/{user_id}/skill-profile` and `PUT /api/users/{user_id}/skill-profile` asserting 200 OK for authorized managers and 403 Forbidden for unauthorized callers in `backend/tests/integration/test_user_skill_profile_api.py`.

### Implementation for User Story 2

- [X] T018 [US2] Implement `get_user_profile(db, actor, user_id)` and `update_user_profile(db, actor, user_id, data)` in `backend/app/services/skill_profile_service.py` enforcing `can_manage_skills` authorization.
- [X] T019 [US2] Add endpoints `GET /api/users/{user_id}/skill-profile` and `PUT /api/users/{user_id}/skill-profile` in `backend/app/api/skill_profiles.py`.

**Checkpoint**: User Story 2 is functional and independently testable.

---

## Phase 5: User Story 3 - Quick-Access Management & Scannable Visibility in User Views (Priority: P2)

**Goal**: Compact preview of assigned skill tags in user lists and user detail views; dedicated quick-access "Manage Skills" modal dialog in Users list and Team Roster.

**Independent Test**: Authorized manager opens user directory, verifies compact skill tags, clicks "Manage Skills" in row actions, updates skills in modal, saves, and sees row preview immediately update without full page reload.

### Tests for User Story 3 🧪
> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [X] T020 [P] [US3] Component test for quick-access modal `SkillManagementModal` in `frontend/src/features/skill-profile/SkillManagementModal.test.tsx`.
- [X] T021 [P] [US3] Component test for user table skill preview and modal trigger in `frontend/src/features/users/UsersPage.test.tsx`.

### Implementation for User Story 3

- [X] T022 [US3] Update `UserPublic` schema in `backend/app/schemas/user.py` to include `skills: list[str] = Field(default_factory=list)` and update `list_users` / `get_user` in `backend/app/services/user_service.py` to eager-load `skill_profile` and populate tag names.
- [X] T023 [US3] Create quick-access modal `frontend/src/features/skill-profile/SkillManagementModal.tsx` accepting `userId` and `userName`, supporting tag add/remove, proficiency selection, bio, and save mutation with TanStack Query cache invalidation (`["users"]`, `["roster"]`, `["skill-profile", userId]`).
- [X] T024 [US3] Extend `frontend/src/features/users/UserFormModal.tsx` with a dedicated "Skills & Bio" section for Super Admin full-user edits.
- [X] T025 [US3] Update `frontend/src/features/users/UsersPage.tsx` to display compact skill badge chips under user name/email and add "Manage Skills" button in the row Actions column opening `SkillManagementModal`.
- [X] T026 [US3] Update `frontend/src/features/users/UserDetailPage.tsx` to render complete skill tags with proficiencies and bio.
- [X] T027 [US3] Update `frontend/src/features/roster/TeamRosterPage.tsx` to add "Manage Skills" action button for Team Leaders managing their roster.

**Checkpoint**: User Story 3 is functional and independently testable.

---

## Phase 6: User Story 4 - Consistent Feeding into Automated Assignment Matching (Priority: P2)

**Goal**: AI ticket assignment engine queries candidate expertise directly from unified skill profile data, formatting tags and proficiency cleanly into candidate prompt.

**Independent Test**: Support member has skill added to profile; ticket requiring that skill is evaluated; recommendation candidate input includes support member with current skills.

### Tests for User Story 4 🧪
> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [X] T028 [P] [US4] Unit test in `backend/tests/unit/test_ai_assignment_candidates.py` verifying candidate profile extraction formats structured skills `[{"name": "Python", "proficiency": "Expert"}]` into descriptive strings `"Python (Expert)"` and handles legacy plain strings.
- [X] T029 [P] [US4] Integration test in `backend/tests/integration/test_ai_assignment_skills.py` confirming newly added skills are immediately reflected in candidate gathering query.

### Implementation for User Story 4

- [X] T030 [US4] Update `_gather_candidates` in `backend/app/services/ai_assignment_service.py` to format `profile.skills` into `CandidateProfile.skills: list[str]` with proficiency annotations, ensuring seamless compatibility with OpenAI client prompt generation.

**Checkpoint**: User Story 4 is functional and independently testable.

---

## Phase 7: User Story 5 - Profile Change Audit Trail (Priority: P3)

**Goal**: All modifications to user skill profiles recorded in append-only `user_history` with actor, action, timestamp, and delta details.

**Independent Test**: Manager updates member's skill proficiency and adds new tag; audit entry is created and readable via `GET /api/users/{user_id}/history`.

### Tests for User Story 5 🧪
> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [X] T031 [P] [US5] Integration test for `GET /api/users/{user_id}/history` in `backend/tests/integration/test_user_history_api.py` validating actor attribution, timestamp, delta details, and permissions.

### Implementation for User Story 5

- [X] T032 [US5] Implement `get_user_history(db, actor, user_id)` in `backend/app/services/skill_profile_service.py` enforcing view permissions (self, Team Leader of user's team, Super Admin).
- [X] T033 [US5] Add endpoint `GET /api/users/{user_id}/history` in `backend/app/api/users.py` returning `list[UserHistoryItemOut]`.
- [X] T034 [US5] Update `frontend/src/features/users/UserDetailPage.tsx` to display recent profile change history entries with actor name, delta, and timestamp.

**Checkpoint**: User Story 5 is functional and independently testable.

---

## Phase 8: Polish & Cross-Cutting Concerns

**Purpose**: Quality gates, static verification, test suite execution, and end-to-end scenario validation.

- [X] T035 [P] Type-check validation: run `mypy app` in `backend/` and `npx tsc --noEmit` in `frontend/` ensuring zero errors and clean contracts.
- [X] T036 [P] Full test suite execution: run `pytest` in `backend/` and `npm run test` in `frontend/`.
- [X] T037 Execute end-to-end validation scenarios documented in `specs/007-skill-profile-management/quickstart.md`.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — can start immediately.
- **Foundational (Phase 2)**: Depends on Setup completion — BLOCKS all user stories.
- **User Stories (Phases 3–7)**: Depend on Foundational phase completion.
  - Phase 3 (US1 - MVP) can proceed immediately after Foundation.
  - Phase 4 (US2) depends on Foundation and extends US1 service functions.
  - Phase 5 (US3) depends on US1 & US2 backend endpoints.
  - Phase 6 (US4) depends on Foundation & US1 data model.
  - Phase 7 (US5) depends on Foundation & US2 endpoints.
- **Polish (Phase 8)**: Depends on all user stories being complete.

### Parallel Opportunities

- Within Phase 1: `T002`, `T003`, `T004`, `T005` can run in parallel.
- Within Phase 3 (US1): Tests `T009`, `T010`, `T011` can run in parallel.
- Within Phase 4 (US2): Tests `T016`, `T017` can run in parallel.
- Within Phase 5 (US3): Tests `T020`, `T021` can run in parallel.
- Within Phase 6 (US4): Tests `T028`, `T029` can run in parallel.
- Within Phase 8 (Polish): `T035`, `T036` can run in parallel.

---

## Implementation Strategy

### MVP First (User Story 1 Only)
1. Complete Phase 1: Setup (`T001`–`T005`).
2. Complete Phase 2: Foundational (`T006`–`T008`).
3. Complete Phase 3: User Story 1 (`T009`–`T015`).
4. **STOP and VALIDATE**: Verify self-service profile update works end-to-end on `/profile`.

### Incremental Delivery
1. Foundation + US1 → Self-service skill profile editing working (MVP).
2. Add US2 → Delegated management for Team Leaders & Super Admins.
3. Add US3 → Quick-access modal in Users/Roster lists & compact preview chips.
4. Add US4 → Automated AI assignment engine candidate extraction enriched.
5. Add US5 → User audit trail logging & detail view display.
6. Phase 8 → Polish, type verification, and full test suite passing.
