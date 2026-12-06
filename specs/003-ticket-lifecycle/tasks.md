# Tasks: Ticket Lifecycle

**Input**: Design documents from `/specs/003-ticket-lifecycle/`

**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/api.md, quickstart.md

**Tests**: Tests ARE required for this feature — the project constitution
(`.specify/memory/constitution.md`, Principle III: Test-First Development,
NON-NEGOTIABLE) mandates failing-test-first for every behavior, and plan.md's
Constitution Check commits to unit tests (state machine + service rules) and
API integration tests per endpoint including the role matrix. Test tasks
appear before implementation tasks in every phase.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

This project mirrors 001/002: `backend/` (FastAPI + SQLAlchemy async + Alembic)
and `frontend/` (React + Vite + TanStack Query) at the repository root. Tests
mirror source layout under `backend/tests/unit` and `backend/tests/integration`.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Verify prerequisites from 001/002 and prepare shared test fixtures.

- [X] T001 Verify 001/002 prerequisites are working (auth/session, roles, teams + `team_leaders` junction, categories with `needs_approval` flag) and review the conventions this feature reuses: `backend/app/models/base.py` (str-enum + native ENUM pattern, `TimestampMixin`), an existing service module (e.g. `category_service`), the `require_role` dependency, `backend/tests/conftest.py` fixtures, and the `frontend/src/features/categories` structure. No file changes in this task.
- [X] T002 [P] Extend `backend/tests/conftest.py` with shared ticket fixtures: users — super admin, Support Team Leader (designated approver), a non-designated team leader, Support Team members A and B, and a non-Support requester; teams — "Support" (with its leader + members A/B) and one non-Support team; categories — one with `needs_approval=true`, one with `needs_approval=false`; plus a helper that creates tickets directly via the service layer for test setup.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Migration, models, schemas, and the state machine that every user story depends on.

**⚠ CRITICAL**: No user story work can begin until this phase is complete.

- [X] T003 [P] Write failing unit tests FIRST in `backend/tests/unit/test_ticket_state_machine.py`: exhaustively check all 30 ordered pairs of the six `TicketStatus` values against the FR-018 edge list — exactly 7 legal transitions (pending_approval→open, pending_approval→rejected, open→in_progress, in_progress→on_hold, on_hold→in_progress, in_progress→done, on_hold→done); every illegal pair refused with a message naming the legal successors; `done`/`rejected` map to empty successor sets (terminal, FR-020). Verify the tests fail because the module does not exist (Constitution III).
- [X] T004 Implement `backend/app/services/ticket_state_machine.py` per research D3: a `TRANSITIONS` constant mapping `TicketStatus → frozenset` of legal successors (exactly the seven FR-018 edges, no special-case `if`s), `assert_transition(current, target)` raising `ValueError` naming `legal_next(current)`, and the `legal_next(current)` helper. Make T003 pass. (Depends on T003.)
- [X] T005 [P] Create `backend/app/models/ticket.py`: `TicketStatus` and `TicketPriority` str enums (`open/pending_approval/in_progress/on_hold/done/rejected`; `low/medium/high/critical`) as native MySQL ENUMs mirroring `UserRole`; `Ticket` model per data-model.md — `category_id` FK→categories.id not null, `description` VARCHAR(2000) not null, `priority`/`status` enums not null, `created_by` FK→users.id not null, `assigned_to` FK→users.id null, `rejection_reason` VARCHAR(500) null, `created_at`/`updated_at` via `TimestampMixin`; indexes on `status`, `assigned_to`, `created_by`, `category_id`.
- [X] T006 [P] Create `backend/app/models/ticket_history.py`: `HistoryEventType` str enum (`created/approved/rejected/assigned/reassigned/status_changed`) as native MySQL ENUM; `TicketHistory` model per data-model.md — `ticket_id` FK→tickets.id not null indexed, `event_type` not null, `actor_id` FK→users.id not null, `from_status`/`to_status` null, `previous_assignee_id`/`new_assignee_id` null, `reason` VARCHAR(500) null, `created_at` with `server_default=func.now()`; **no `updated_at`** (append-only, research D2); indexes `ticket_id` and composite `(created_at, id)`.
- [X] T007 Create `backend/alembic/versions/0003_create_tickets.py` per research D8: **up** creates `tickets` then `ticket_history` (FK→tickets) with all FKs to `users`/`categories` and the indexes from data-model.md, native enums via SQLAlchemy `Enum(native_enum=True)`; **down** drops `ticket_history` then `tickets`. Verify `alembic upgrade head`, `alembic downgrade -1`, and re-`upgrade head` all succeed (Constitution V gate). (Depends on T005, T006.)
- [X] T008 [P] Create `backend/app/schemas/ticket.py` (Pydantic v2, Constitution II): `TicketCreate` — `category_id` required int, `description` required 1–2000 chars after trim (FR-001/FR-002), `priority` required `TicketPriority` (FR-002); `TicketOut` with nested category/creator/assignee summaries per contracts/api.md `Ticket` shape; `TicketHistoryOut` per contracts/api.md `TicketHistoryEntry` shape; `RejectRequest` — `reason` optional ≤500 chars (FR-007); `AssignRequest` — `assignee_id` required int; `StatusChangeRequest` — `to_status` required `TicketStatus`.

**Checkpoint**: Foundation ready — migration upgrades/downgrades cleanly, state machine unit-tested, all user stories can begin.

---

## Phase 3: User Story 1 — Team Member raises a ticket (Priority: P1) 🎯 MVP

**Goal**: Any signed-in user raises a ticket (active category + description + priority); status is `open` or `pending_approval` per the category's `needs_approval` flag; creator, timestamp, and a `created` history entry are recorded; the ticket is visible in the list per visibility rules (research D6) and viewable in detail.

**Independent Test**: Sign in as a Team Member; create one ticket in a "Needs Approval = false" category (→ `open`) and one in a "Needs Approval = true" category (→ `pending_approval`); verify each ticket's status, creator, creation timestamp, and `created` history entry; verify missing-field/deactivated-category/unknown-category submissions are rejected.

### Tests for User Story 1 (write FIRST, verify they FAIL)

- [X] T009 [P] [US1] Write failing integration tests for `POST /api/tickets` in `backend/tests/integration/test_tickets.py`: creation → `open` when flag false; → `pending_approval` when flag true, including a Team Leader creator (spec scenario 6 — leaders not exempt); a `created` history entry with actor and timestamp; 422 missing/blank description, missing priority, priority outside the four values; 409 deactivated category; 404 unknown category_id; 401 unauthenticated (FR-001–FR-004).
- [X] T010 [P] [US1] Write failing integration tests for `GET /api/tickets` and `GET /api/tickets/{ticket_id}` in `backend/tests/integration/test_tickets.py`: visibility scoping — super_admin and Support Team Leader see all tickets, everyone else only created-or-assigned (research D6); filters `?status`, `?assigned_to`, `?created_by`; newest first; 422 unknown filter value; detail 404 unknown ticket, 403 ticket outside caller's visibility; `rejection_reason` null except when rejected (FR-025/FR-026 groundwork).

### Implementation for User Story 1

- [X] T011 [US1] Implement `create_ticket`, `list_tickets`, and `get_ticket` in `backend/app/services/ticket_service.py`: create validates the category exists and is **active** (404/409 per contract), sets initial status from the live `needs_approval` flag (FR-003), records creator, writes the `created` history entry in the same transaction (FR-004, population matrix: `to_status` filled, all else null); list applies visibility (D6), filters, newest first; get enforces visibility (403/404). (Depends on T005–T008.)
- [X] T012 [US1] Implement `POST /api/tickets`, `GET /api/tickets`, and `GET /api/tickets/{ticket_id}` in `backend/app/api/tickets.py` (any authenticated user; typed schemas, no raw rows — Constitution IV/VI); register the tickets router in `backend/app/main.py`. (Depends on T011.)
- [X] T013 [US1] Frontend: run `npm run generate-api` against the running backend to regenerate typed API clients, then create TanStack Query hooks (create ticket, list with filters, get detail) in `frontend/src/features/tickets/`. (Depends on T012.)
- [X] T014 [US1] Frontend: ticket list view + create form (active-category select, description textarea, priority picker) in `frontend/src/features/tickets/`; wire route and navigation. (Depends on T013.)
- [X] T015 [US1] Frontend: minimal ticket detail view fetching `GET /api/tickets/{id}` — fields, status badge, creator/assignee summaries, `rejection_reason` shown when rejected — as the shell later stories attach actions to. (Depends on T013, T014.)

**Checkpoint**: User Story 1 fully functional and testable independently — a member can create tickets in both category types and see them listed with correct status and history.

---

## Phase 4: User Story 2 — Team Leader approves or rejects pending tickets (Priority: P1)

**Goal**: The designated approver (active leader(s) of the "Support" team, research D1) approves a PENDING_APPROVAL ticket (→ `open`) or rejects it with an optional reason (→ `rejected`, terminal, reason visible to the creator); every decision recorded in history with actor, timestamp, decision, and reason.

**Independent Test**: Create a ticket in an approval-needed category; sign in as the Support Team Leader; approve one ticket and reject another with a reason; verify resulting statuses, the reason's visibility to the creator, and the history entries.

### Tests for User Story 2 (write FIRST, verify they FAIL)

- [X] T016 [P] [US2] Write failing integration tests for `POST /api/tickets/{id}/approve` and `/reject` in `backend/tests/integration/test_tickets.py`: approve → `open` + `approved` history entry (from/to statuses, actor, timestamp); reject with reason → `rejected` + `rejection_reason` visible to the creator + `rejected` history entry carrying the reason; reject without reason succeeds (FR-007); 409 approving/rejecting a ticket not in `pending_approval` (REJECTED terminal, FR-009); 403 non-designated team leader; 403 ticket creator attempting to approve/reject their own ticket (FR-008); 409 when the Support team has no active leader (no designated approver configured, research D1).
- [X] T017 [P] [US2] Write failing role-matrix tests in `backend/tests/integration/test_ticket_role_matrix.py` covering approve/reject × {super_admin ✖, Support Team Leader ✔ unless creator, other team_leader ✖, Support member ✖, other member ✖} per the matrix in contracts/api.md (SC-005).

### Implementation for User Story 2

- [X] T018 [US2] Implement `approve_ticket` and `reject_ticket` in `backend/app/services/ticket_service.py`: resolve designated approver(s) = active leaders of the team named "Support" (case-insensitive) via the existing `team_leaders` junction, reusing the `SUPPORT_TEAM_NAME` convention (research D1); begin transaction with `SELECT … FOR UPDATE` on the ticket row and re-validate status inside the lock (research D4); enforce the self-approval ban (FR-008); validate via `assert_transition` (pending_approval→open / →rejected); write `approved`/`rejected` history per the population matrix (reason only when given); 409 configuration error when no active Support leader exists. (Depends on T004, T011.)
- [X] T019 [US2] Implement `POST /api/tickets/{ticket_id}/approve` and `POST /api/tickets/{ticket_id}/reject` in `backend/app/api/tickets.py` per contracts/api.md status/error codes. (Depends on T018.)
- [X] T020 [US2] Frontend: approvals queue view in `frontend/src/features/tickets/` — list via `GET /api/tickets?status=pending_approval`, approve button, reject button with optional reason input, visible notice when no approver is configured, invalidation of ticket queries on success. (Depends on T013, T019.)

**Checkpoint**: User Stories 1 AND 2 work independently — approval-needed tickets can be created and decided, REJECTED is terminal with reason visible to the creator.

---

## Phase 5: User Story 3 — Tickets are manually assigned and reassigned (Priority: P1)

**Goal**: Super Admin or the Support Team Leader assigns an OPEN unassigned ticket to an active Support Team member and reassigns an already-assigned workable (open/in_progress/on_hold) ticket; assignment never changes status; each action recorded in history with actor, timestamp, previous and new assignee. Single self-contained `assign` operation — the seam for the future AI-selection spec (FR-016, research D7).

**Independent Test**: Create a ticket in a no-approval category; assign it to a Support Team member; reassign it to a different member; verify the assignee changes, status is unchanged, and both history entries record from-whom/to-whom.

### Tests for User Story 3 (write FIRST, verify they FAIL)

- [X] T021 [P] [US3] Write failing integration tests for `POST /api/tickets/{id}/assign` in `backend/tests/integration/test_tickets.py`: first assignment of an OPEN ticket → `assigned` history entry (previous_assignee null, new assignee set, actor, timestamp), status still `open`; reassignment while `in_progress` keeps status + `reassigned` history entry with previous/new assignees; new assignee gains transition rights, previous one loses them; 403 Support member / plain member attempting assignment (FR-014); 409 assignee not an active Support Team member (FR-013); 404 unknown assignee_id; 409 assigning a ticket in `pending_approval`, `rejected`, or `done` (FR-013).
- [X] T022 [P] [US3] Extend `backend/tests/integration/test_ticket_role_matrix.py` with assign/reassign × {super_admin ✔, Support Team Leader ✔, other team_leader ✖, Support member ✖, other member ✖} per contracts/api.md.

### Implementation for User Story 3

- [X] T023 [US3] Implement `assign_ticket(db, ticket, assignee, actor)` in `backend/app/services/ticket_service.py` as a single self-contained operation (FR-016/D7 — no plugin abstraction, just one function): `FOR UPDATE` + in-lock re-validation; require workable status (`open`/`in_progress`/`on_hold`); validate assignee is an active Support Team member (case-insensitive team-name match, active account — research D6); choose `assigned` vs `reassigned` event type; write history with previous/new assignee; never touch `status`. (Depends on T004, T011.)
- [X] T024 [US3] Implement `POST /api/tickets/{ticket_id}/assign` in `backend/app/api/tickets.py` (role-gated to `super_admin` / Support Team Leader). (Depends on T023.)
- [X] T025 [US3] Frontend: assign/reassign UI on the ticket detail view in `frontend/src/features/tickets/` — assignee picker limited to active Support Team members, visible to super_admin/Support Team Leader only, with `assigned_to` display and query invalidation. (Depends on T015, T024.)

**Checkpoint**: OPEN tickets become owned; reassignment works mid-flight without touching status; wrong-role and unworkable-state attempts are refused.

---

## Phase 6: User Story 4 — Assigned member works the ticket through a validated status machine (Priority: P1)

**Goal**: The assigned Support member (or a Super Admin on any ticket) walks the ticket OPEN → IN_PROGRESS → ON_HOLD ↔ IN_PROGRESS → DONE via the explicit state machine; every illegal transition refused with a message naming the legal ones; every legal transition recorded in history with actor, timestamp, from/to statuses; conflicting concurrent mutations serialize so exactly one wins (research D4).

**Independent Test**: Assign a ticket; walk it OPEN → IN_PROGRESS → ON_HOLD → IN_PROGRESS → DONE verifying each step's status and history entry; attempt DONE → IN_PROGRESS and verify refusal.

### Tests for User Story 4 (write FIRST, verify they FAIL)

- [X] T026 [P] [US4] Write failing integration tests for `POST /api/tickets/{id}/status` in `backend/tests/integration/test_tickets.py`: legal walk open→in_progress→on_hold→in_progress→done each with a `status_changed` history entry (from/to, actor, timestamp); illegal open→done and open→on_hold refused with a message naming the only legal next status (SC-003); done→in_progress and any action on `rejected` refused as terminal (FR-020); 403 for a Support member B acting on a ticket assigned to member A (FR-019); super_admin may act on any ticket; a deactivated former assignee is denied (spec edge case); two conflicting concurrent mutations on the same ticket — exactly one succeeds, no duplicate/partial history rows (spec edge case, research D4).
- [X] T027 [P] [US4] Write failing unit tests for service rules in `backend/tests/unit/test_ticket_service.py` (terminal states as source of no transitions, self-approval ban, assignability rules — workable statuses only, active-Support-member requirement, append-only history shape: history written only via the internal add path, no update/delete code path exists) and extend `backend/tests/integration/test_ticket_role_matrix.py` with status-change × all roles (super_admin any ticket; others only if assigned) per contracts/api.md.

### Implementation for User Story 4

- [X] T028 [US4] Implement `change_status` in `backend/app/services/ticket_service.py`: `FOR UPDATE` on the ticket row, re-read + validate status inside the lock, actor rule — the current `assigned_to` member (must still be active) or a `super_admin` (FR-019), `assert_transition` for FR-018 validation, write `status_changed` history entry, single committed transaction guaranteeing exactly-one-winner under concurrency. (Depends on T004, T011.)
- [X] T029 [US4] Implement `POST /api/tickets/{ticket_id}/status` in `backend/app/api/tickets.py`, mapping state-machine refusals to 409 with the legal-transitions message (SC-003). (Depends on T028.)
- [X] T030 [US4] Frontend: status action buttons on the ticket detail view in `frontend/src/features/tickets/` — visible to the assigned member / super admin, surfacing 409 messages (legal transitions, terminal states) from the API; query invalidation on success. (Depends on T015, T029.)

**Checkpoint**: Full working lifecycle OPEN → DONE walkable by assignees; 100% of illegal transitions refused with explanations; concurrency-safe.

---

## Phase 7: User Story 5 — Anyone involved can view a ticket's immutable history (Priority: P2)

**Goal**: Everyone who can see a ticket can view its full chronological history — event type, actor, timestamp, and event-specific details — and no interface exists to alter an entry, for anyone including Super Admin (FR-022–FR-024).

**Independent Test**: Take one ticket through creation, assignment, and two status transitions; read its history and verify all four events appear in order with actor and timestamp; verify no route can modify or delete an entry.

### Tests for User Story 5 (write FIRST, verify they FAIL)

- [X] T031 [P] [US5] Write failing integration tests for `GET /api/tickets/{id}/history` in `backend/tests/integration/test_tickets.py`: chronological order with ties broken by id; after creation + assignment + two status changes, ≥4 entries in order each with event type, actor, timestamp, and per-event details per the population matrix (SC-004); rejection entry with reason visible to the creator; 403 outside visibility / 404 unknown ticket, same rule as detail (FR-024); no PUT/PATCH/DELETE route exists for history entries — attempts return 405 (FR-022).

### Implementation for User Story 5

- [X] T032 [US5] Implement `get_history` in `backend/app/services/ticket_service.py`: visibility check identical to `get_ticket` (research D6), read ordered by `created_at, id`, read-only (no mutation functions exist in the module — structural append-only guarantee, research D2). (Depends on T011.)
- [X] T033 [US5] Implement `GET /api/tickets/{ticket_id}/history` in `backend/app/api/tickets.py` returning `TicketHistoryEntry[]`. (Depends on T032.)
- [X] T034 [US5] Frontend: history timeline section on the ticket detail view in `frontend/src/features/tickets/` — ordered entries showing event type, actor, timestamp, and details (reason for rejection, from/to statuses, previous/new assignees). (Depends on T015, T033.)

**Checkpoint**: All user stories independently functional — full audit trail visible and provably immutable.

---

## Phase 8: Polish & Cross-Cutting Concerns

**Purpose**: End-to-end journeys, quality gates, and contract verification.

- [X] T035 Write the SC-001 and SC-002 end-to-end API journey tests in `backend/tests/integration/test_tickets.py`: SC-001 — approval-needed ticket created → rejected with reason → reason visible to creator → full two-entry trail, then approve/assign/status attempts all refused as terminal; SC-002 — no-approval ticket created → assigned → in_progress → on_hold → in_progress → done with every step in history, then done→in_progress refused.
- [X] T036 Run backend quality gates and make them pass: `cd backend && pytest` (all unit + integration + role-matrix tests green) and `cd backend && mypy app` (strict, no suppressions) — Constitution II/III gates.
- [X] T037 [P] Run frontend quality gates and make them pass: `cd frontend && npm run test` (Vitest + React Testing Library) and `cd frontend && npx tsc --noEmit` (strict) — Constitution II gate.
- [X] T038 Verify contract sync and run quickstart validation: confirm the live OpenAPI schema exposes exactly the 8 endpoints with the contracts/api.md status/error codes and frontend types are regenerated (Constitution IV); then walk quickstart.md Scenarios 1–5 manually (including the concurrent-actions scenario) against `alembic upgrade head`-migrated data.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — starts immediately. T002's fixtures are needed by every test task that follows.
- **Foundational (Phase 2)**: Depends on Setup. T003 (failing state-machine tests) precedes T004 (implementation) per Constitution III; T005/T006 precede T007 (migration needs the models' metadata); T008 is independent of T004–T007. **This phase BLOCKS all user stories.**
- **User Stories (Phases 3–7)**: All depend on Foundational completion. They are sequenced P1 → P2 here, but US2/US3/US4 depend on US1's service/router groundwork (T011/T012) and share `ticket_service.py` — so in practice build US1 first, then US2/US3/US4 can proceed (US4's actor rules reference assignment state from US3, so US3 before US4 avoids rework). US5 depends only on the read path from US1 plus history writes from earlier stories being exercised in its tests.
- **Polish (Phase 8)**: Depends on all user stories being complete.

### User Story Dependencies

- **US1 (Phase 3)**: Foundational only. Delivers the service module, router registration, and frontend feature shell everything else plugs into.
- **US2 (Phase 4)**: Needs US1's `create_ticket` to produce pending tickets (T009 fixtures use it) and `ticket_service.py` to exist. No dependency on US3/US4.
- **US3 (Phase 5)**: Needs US1. Uses the state machine only for the workable-status check, not new transitions.
- **US4 (Phase 6)**: Needs US1; its tests exercise assigned tickets, so US3's assign operation (T023) must exist first — build US3 before US4 (or seed assignment via fixtures).
- **US5 (Phase 7)**: Needs US1's visibility + detail groundwork; its journey test exercises events written by US2/US3/US4, so run last among stories.

### Within Each User Story

- Tests are written FIRST and verified to FAIL (Constitution III).
- Service functions before endpoints; endpoints before frontend hooks; hooks before views.
- Story complete before the next priority starts (single-developer path).

### Parallel Opportunities

- Phase 2: T003 (tests), T005, T006, T008 are independent files — run together; T004 after T003; T007 after T005+T006.
- Within every story phase, test tasks marked [P] (different files or disjoint additions) can run together before implementation.
- Frontend hook/view tasks across different stories touch different files and can parallelize once their endpoints exist.
- With multiple developers after Phase 3: A → US2, B → US3, then both converge on US4, C → US5.

---

## Parallel Example: User Story 1

```bash
# Launch both test tasks together (different test scopes, both fail-first):
Task: "T009 Integration tests for POST /api/tickets in backend/tests/integration/test_tickets.py"
Task: "T010 Integration tests for GET /api/tickets and GET /api/tickets/{id} in backend/tests/integration/test_tickets.py"

# Then, sequentially (same service module / same router file):
Task: "T011 create_ticket / list_tickets / get_ticket in backend/app/services/ticket_service.py"
Task: "T012 Endpoints + router registration"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup (T001–T002)
2. Complete Phase 2: Foundational (T003–T008) — migration + models + state machine verified
3. Complete Phase 3: User Story 1 (T009–T015)
4. **STOP and VALIDATE**: a member can create tickets in both category types, see them listed with correct status and a creation history entry
5. Deploy/demo if ready

### Incremental Delivery

1. Setup + Foundational → foundation ready
2. US1 → tickets exist and are visible → **MVP demo**
3. US2 → approval gating works end to end (SC-001 journey nearly complete)
4. US3 → tickets get owners; the FR-016 AI seam is in place
5. US4 → full working lifecycle to DONE (SC-002 journey complete, SC-003 enforced)
6. US5 → complete immutable audit trail (SC-004)
7. Polish → journeys, gates, quickstart validation (SC-005 proven by the role matrix)

### Parallel Team Strategy

1. Team completes Setup + Foundational together
2. Once Phase 3 (US1) lands:
   - Developer A: User Story 2 (approval)
   - Developer B: User Story 3 (assignment)
3. US4 (status machine) after US3 merges; Developer C: US5 (history reads) any time after US1
4. Stories integrate independently — each appends history entries without breaking the others

---

## Notes

- [P] tasks = different files (or disjoint additions), no dependencies
- [Story] label maps task to specific user story for traceability
- Every test task is written and verified failing before its implementation task (Constitution III — non-negotiable)
- History is append-only by construction: no update/delete path exists in `ticket_service.py`, `TicketHistory` has no `updated_at`, and tests lock it in (FR-022, research D2)
- All mutating operations begin with `SELECT … FOR UPDATE` and re-validate inside the lock (research D4)
- Commit after each task or logical group
- Stop at any checkpoint to validate the story independently
- Avoid: vague tasks, same-file conflicts, cross-story dependencies that break independence
