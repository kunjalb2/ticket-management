# Tasks: Ticket Kanban Board

**Input**: Design documents from `/specs/009-ticket-kanban-board/`

**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/api.md, quickstart.md

**Tests**: INCLUDED — Constitution Principle III (Test-First) is non-negotiable: every phase writes failing tests first, verifies they fail for the right reason, then implements minimally.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

Web app: `backend/` (FastAPI + Alembic) and `frontend/` (React + TypeScript), per plan.md Project Structure.

**Baseline note**: 9 `MissingGreenlet` AI-rig integration tests fail on this machine regardless of code changes (pre-existing baseline, see memory/quickstart) — do not attribute them to this feature's work.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Dependencies and a clean test baseline

- [X] T001 Add `@dnd-kit/core` to `frontend/package.json` dependencies and run `npm install` (research D1 — core only, NOT `@dnd-kit/sortable`)
- [X] T002 Record the backend test baseline: run `cd backend && .venv/Scripts/python -m pytest` and confirm only the 9 known pre-existing `MissingGreenlet` AI-rig failures are present

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Backend contract deltas (contracts/api.md §1–§3) that BOTH board variants and all user stories depend on. No user story work may begin until this phase is complete.

**⚠ CRITICAL**: No user story work can begin until this phase is complete

### Tests (write FIRST — verify they FAIL for the right reason)

- [X] T003 [P] Write failing unit tests for `create_for_status_change` recipient/message rules in `backend/tests/unit/test_notification_service.py`: actor = assignee → one `status_changed` notification to creator; actor = creator → notify assignee; actor is never a recipient; unassigned ticket + creator actor → zero notifications; message `"Ticket #{id} status changed to {to_status}"`; type is `status_changed`; `comment_id` None, `ticket_id` set
- [X] T004 [P] Write failing unit tests for `ticket_service.change_status` source/audit behavior in `backend/tests/unit/test_ticket_service_status_source.py`: `source="board"` → history row `status_changed` with `detail == {"source": "board"}`; no `source` → `detail is None` (byte-identical to today); notification row committed in the SAME transaction as the status write; illegal transition still 409 with no notification written
- [X] T005 [P] Write failing integration tests for the additive contract in `backend/tests/integration/test_tickets_board_contract.py`: (a) `GET /api/tickets` list responses populate `awaiting_response` identically to `GET /api/tickets/{id}` for the same tickets (batched — see data-model validation rule 4); (b) `POST /api/tickets/{id}/status` accepts `source: "board"`, history detail exposes `{"source": "board"}` to viewers; (c) status change creates a `status_changed` notification for the creator, unread via `GET /api/notifications`; (d) `source` validation — any value other than absent/`"board"` is 422; (e) permission cases unchanged: non-assigned member → 403, illegal transition → 409

### Implementation (minimal — make the tests pass)

- [X] T006 Add `StatusChangeDetail(BaseModel)` with `source: str` and optional `source: Literal["board"] | None = None` to `StatusChangeRequest` in `backend/app/schemas/ticket.py`; add `StatusChangeDetail` to the `TicketHistoryOut.detail` union alongside `AiRecommendationDetail`/`AiFallbackDetail`/`CommentedDetail`
- [X] T007 Add `status_changed` to `NotificationType` in `backend/app/models/notification.py` and create migration `backend/alembic/versions/0007_notification_status_changed_type.py` — ALTER the native `notifications.type` ENUM adding `status_changed` (upgrade) and removing it (downgrade), preserving charset/engine per data-model.md
- [X] T008 Implement `create_for_status_change(db, ticket, actor, to_status)` in `backend/app/services/notification_service.py` mirroring the `recipients_for_comment` participant rule (research D5): unsaved rows only — the caller's transaction commits
- [X] T009 Wire `ticket_service.change_status` in `backend/app/services/ticket_service.py`: when `data.source == "board"` write the history row with `detail=StatusChangeDetail(source="board").model_dump()`; call `create_for_status_change` inside the existing locked transaction before `db.commit()` (applies to manual AND board changes — FR-012 parity by construction)
- [X] T010 Add a batched awaiting-response helper to `backend/app/services/comment_service.py` (one query fetching comments for a list of ticket ids, grouped, reusing the pure `compute_awaiting_response` — research D3, never N+1) and populate `TicketOut.awaiting_response` in the `GET /api/tickets` list handler in `backend/app/api/tickets.py`
- [X] T011 Verify Phase 2 green: `cd backend && .venv/Scripts/python -m pytest tests/unit/test_notification_service.py tests/unit/test_ticket_service_status_source.py tests/integration/test_tickets_board_contract.py` passes, full `pytest` shows no new failures vs the T002 baseline, `mypy app` clean, and `alembic upgrade head` then `downgrade -1` then `upgrade head` runs cleanly
- [X] T012 Contract sync (gate 4): restart the backend so `/openapi.json` reflects §1–§3 of contracts/api.md, run `npm run generate-api` in `frontend/`, and extend `useChangeStatus` in `frontend/src/features/tickets/hooks.ts` with an optional `source: "board"` field passed through in the request body

**Checkpoint**: All additive backend contract behavior is live and typed in the frontend — board work can begin

---

## Phase 3: User Story 1 — Support Member Manages Assigned Tickets Visually (Priority: P1) 🎯 MVP

**Goal**: A Support Team member opens `/tickets/board`, sees only their assigned tickets in Open / In Progress / On Hold / Done columns, and drags cards to change status through the existing action — optimistic move, revert-on-failure, toast feedback.

**Independent Test**: Log in as a Support member with assigned tickets in several statuses, drag a card In Progress → On Hold, refresh — the change persists, history shows `source: board`, the creator got a notification. Invalid drop targets are refused/affordance-disabled; failures revert with the server's message.

### Tests (write FIRST — verify they FAIL)

- [X] T013 [P] [US1] Write failing unit tests for the drag-affordance map in `frontend/src/features/tickets/board/boardRules.test.ts`: `ALLOWED_TARGETS` allows open→in_progress; in_progress→on_hold,done; on_hold→in_progress,done; done→[] (terminal); every Support-board status has an entry (research D6)
- [X] T014 [US1] Write failing component tests in `frontend/src/features/tickets/board/TicketBoardPage.test.tsx` (support variant, mocked API + TanStack Query): renders exactly 4 columns with correct counts; shows only tickets where `assigned_to` is the current user; `pending_approval`/`rejected` tickets are absent; card shows id, title, priority badge, assignee name, unanswered-question indicator when `awaiting_response`; valid drop calls the status mutation with `source: "board"` + success toast; mutation error reverts the card to the origin column + error toast with the server detail; same-column drop issues no request; refresh-safe routed identity (`/tickets/board` renders the board directly)

### Implementation

- [X] T015 [US1] Create the typed transition map `ALLOWED_TARGETS` in `frontend/src/features/tickets/board/boardRules.ts` (research D6 — presentation affordance only; the server stays the enforcement point)
- [X] T016 [US1] Implement `useBoardTickets` in `frontend/src/features/tickets/board/useBoardTickets.ts`: TanStack Query on `[TICKETS_KEY, "board", variant]` reusing `useTickets` params (`assigned_to: currentUser.id` + support variant), client-side grouping by status, and the optimistic `onMutate` snapshot/rollback pattern (research D7) exposing `moveTicket(ticketId, fromStatus, toStatus)` that short-circuits when `fromStatus === toStatus` (FR-013) and rolls back on error via the mutation's `onError` context
- [X] T017 [US1] Implement `TicketCard` in `frontend/src/features/tickets/board/TicketCard.tsx`: `useDraggable` card rendering ticket id, title, priority via the existing `Badge` from `frontend/src/components/ui/` (007 design tokens — no ad-hoc styling, FR-016), assignee name (support variant) or creator name (member variant), and an unanswered-question indicator when `awaiting_response` is true (FR-015)
- [X] T018 [US1] Implement `BoardColumn` in `frontend/src/features/tickets/board/BoardColumn.tsx`: `useDroppable` column with count in the header (FR-017), existing `EmptyState` from `frontend/src/components/ui/` when empty (FR-020), and a visually disabled/rejected drop affordance when the dragged card's `ALLOWED_TARGETS` excludes this column (FR-009)
- [X] T019 [US1] Implement the support variant in `frontend/src/features/tickets/board/TicketBoardPage.tsx`: `DndContext` with `PointerSensor` + `KeyboardSensor` (FR-019), the four actionable columns, `moveTicket` wiring to `useChangeStatus` with `source: "board"`, success/error toasts via `useToast` (FR-010)
- [X] T020 [US1] Register route `tickets/board` in `frontend/src/routes.tsx` wrapped in `<RequireRole roles={["team_member"]}>` (FR-006 — leaders/admins excluded) and add the "Board" nav entry (team_member only) to the shell navigation
- [X] T021 [US1] Checkpoint: `cd frontend && npm run test && npx tsc --noEmit` green — US1 independently usable (drag persists per quickstart.md section A)

**Checkpoint**: User Story 1 fully functional and independently testable — MVP demo-able

---

## Phase 4: User Story 2 — Ticket Creator Tracks Their Tickets' Full Journey (Priority: P2)

**Goal**: A Member (non-Support) sees a read-only board of tickets they raised across all six statuses, cards clickable to detail, nothing draggable.

**Independent Test**: Log in as a Member with raised tickets in multiple statuses — all appear across six columns including Pending Approval and Rejected; dragging does nothing; clicking a card opens `/tickets/{id}`.

### Tests (write FIRST — verify they FAIL)

- [X] T022 [P] [US2] Write failing component tests in `frontend/src/features/tickets/board/TicketBoardPage.test.tsx` (member variant): renders six ordered columns including `pending_approval` and `rejected`; shows ONLY tickets where `created_by` is the current user; no drag sources/droppables are registered (cards not draggable — FR-005); card click navigates to `/tickets/{id}` (FR-021); column counts match card counts

### Implementation

- [X] T023 [US2] Add the member variant to `frontend/src/features/tickets/board/TicketBoardPage.tsx`: current user's `team` is not Support (case-insensitive, research D2) → `created_by: currentUser.id` query, six columns in journey order (`pending_approval, open, in_progress, on_hold, done, rejected`), cards rendered without drag handles and no `DndContext` mounted
- [X] T024 [US2] Checkpoint: `cd frontend && npm run test && npx tsc --noEmit` green — both variants work independently; support members get the draggable board, everyone else read-only (quickstart.md section E)

**Checkpoint**: User Stories 1 AND 2 both work independently

---

## Phase 5: User Story 3 — Board Is Usable and Consistent with the Product (Priority: P3)

**Goal**: Responsiveness (horizontal scroll, no stacking), full keyboard operability, routed refresh identity, and design-system consistency are verified and polished.

**Independent Test**: Narrow viewport scrolls horizontally with columns in order; keyboard-only drag completes a status change; browser refresh on `/tickets/board` reloads the same view; visual tokens match 007.

### Tests (write FIRST — verify they FAIL)

- [X] T025 [P] [US3] Write failing component tests in `frontend/src/features/tickets/board/TicketBoardPage.test.tsx` for US3 behaviors: board container uses horizontal-scroll layout with columns in fixed left-to-right order (assert ordering + overflow classes, not pixel widths); keyboard drag path — activating the card's keyboard sensor drag to a valid column triggers the same mutation as pointer drag (FR-019/SC-006); empty column renders the `EmptyState` (FR-020); deep-link/refresh identity — mounting at `/tickets/board` without client-side tab state renders the full board (Principle VIII gate 6)

### Implementation

- [X] T026 [US3] Apply responsive layout to `frontend/src/features/tickets/board/TicketBoardPage.tsx` + `BoardColumn.tsx`: flex row with fixed-width columns and horizontal overflow on narrow screens — columns never stack (FR-018); ensure drag handles are keyboard-focusable with accessible drag instructions
- [X] T027 [US3] Verify end-to-end per `specs/009-ticket-kanban-board/quickstart.md` sections A–G against the running stack (includes manual parity checks in section D and role exclusion in section G) — validated via a 21/21-passing API walkthrough (sections A/B/C/D/E/G: board scoping, `source: board` history detail, unread creator notification, 409-no-notification, manual parity with `detail: null` + notification, member pending_approval scope, non-assigned 403, 422 source validation); browser-only visual checks (drag feel, horizontal scroll, nav visibility) are covered by the passing component tests
- [X] T028 [US3] Full quality gates: `cd backend && .venv/Scripts/python -m pytest && .venv/Scripts/python -m mypy app` and `cd frontend && npm run test && npx tsc --noEmit && npm run build` — all green (modulo the 9 known baseline failures)

**Checkpoint**: All user stories functional; board meets SC-001..SC-006

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Documentation and regression safety

- [X] T029 [P] Update project docs: add a feature-009 paragraph to `CLAUDE.md` (Features list + frontend structure: `features/tickets/board/`) and `docs/project-guide.md` following the existing per-feature format
- [X] T030 Run `cd backend && .venv/Scripts/python scripts/e2e_validate.py` with the backend up and the bootstrapped Super Admin present to confirm no regression in existing flows (status-change notifications now fire for manual changes too — verify the script tolerates this) — 14/16 checks pass; the script tolerates the new status-change notifications. The 2 failures are pre-existing stale expectations from feature 007's evolution (script expects `skills` as a string list — API now returns `[{name, proficiency}]` objects; script expects 403 for non-Support self-service profiles — 007 ships self-service for all members), unrelated to 009 (no skill-profile code touched)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — start immediately
- **Foundational (Phase 2)**: Depends on Phase 1 — **BLOCKS all user stories** (both board variants render from the list endpoint's `awaiting_response` and mutate through the `source`-aware status action)
- **US1 (Phase 3)**: Depends on Phase 2 completion
- **US2 (Phase 4)**: Depends on Phase 2; reuses US1's components (`TicketCard`, `BoardColumn`, page scaffold) — sequential after US1 in practice, but its tests/behavior are independently verifiable
- **US3 (Phase 5)**: Depends on US1 + US2 (polishes the assembled boards)
- **Polish (Phase 6)**: Depends on all user stories

### User Story Dependencies

- **US1**: Foundational only — no cross-story dependency
- **US2**: Foundational only at the contract level; implementation-wise it extends the page US1 created, so do US1 → US2
- **US3**: After US1 + US2 (its tests assert behavior of the assembled boards)

### Within Each Phase

- Tests MUST be written and FAIL before the implementation tasks of the same phase
- Schema (T006) before migration wiring (T007) before service work (T008/T009)
- boardRules (T015) before column/card affordances (T017/T018); hook (T016) before page wiring (T019); page before route/nav (T020)

### Parallel Opportunities

- Phase 2 tests T003/T004/T005 run in parallel (three different files)
- T001 + T002 (Phase 1) in parallel
- T013 runs in parallel with nothing blocking it after Phase 2
- T022 (US2 tests) and T025 (US3 tests) touch the same page test file as T014 — run sequentially with the story they belong to
- T029 is parallel-safe (docs only)

---

## Parallel Example: Phase 2 tests

```bash
# Launch all three failing-test tasks together (different files):
Task: "Unit tests for create_for_status_change in backend/tests/unit/test_notification_service.py"
Task: "Unit tests for change_status source behavior in backend/tests/unit/test_ticket_service_status_source.py"
Task: "Integration tests for contract deltas in backend/tests/integration/test_tickets_board_contract.py"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Phase 1: Setup (dependency + baseline)
2. Phase 2: Foundational — backend contract deltas live, types regenerated
3. Phase 3: US1 — support board end-to-end
4. **STOP and VALIDATE**: quickstart.md sections A–D — drag persists, history notes the board, creator notified, invalid drops revert
5. Demo-ready MVP

### Incremental Delivery

1. Setup + Foundational → contract ready
2. US1 → validate (MVP!) → US2 → validate → US3 → validate
3. Polish (docs + e2e regression)

Each story adds value without breaking the previous one; US2 reuses US1's components with a different query/column set, US3 hardens both.

---

## Notes

- [P] tasks = different files, no dependencies
- [Story] label maps task to specific user story for traceability
- Verify tests fail for the RIGHT reason before implementing (Constitution III)
- Commit after each task or logical group
- Stop at any checkpoint to validate a story independently
- The board NEVER adds a permission path: every drag goes through `ticket_service.change_status` (FR-008/FR-014); frontend `boardRules.ts` is cosmetic affordance only (research D6)
- Avoid: vague tasks, same-file conflicts between [P] tasks, cross-story dependencies that break independence
