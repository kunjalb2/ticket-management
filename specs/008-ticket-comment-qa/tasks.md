---
description: "Task list for feature 008 Ticket Comment Q&A"
---

# Tasks: Ticket Comment Q&A

**Input**: Design documents from `/specs/008-ticket-comment-qa/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/api.md, quickstart.md — all complete.

**Tests**: INCLUDED — Constitution Principle III (Test-First) is NON-NEGOTIABLE. Every phase writes failing tests FIRST, verifies they fail for the right reason, then implements minimally.

**Organization**: Tasks grouped by user story. US1 = comment thread, US2 = Q&A framing, US3 = leader/admin visibility + audit, US4 = notification foundation + triggers.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (US1–US4)
- Exact file paths included in every description

## Path Conventions

- Web app: `backend/app/` (models → schemas → services → api) and `frontend/src/`
- Backend tests: `backend/tests/unit/` + `backend/tests/integration/` (httpx ASGITransport)
- Frontend tests colocated with components (vitest)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Verify clean baseline before any new code.

- [x] T001 Verify green baseline: run `cd backend && .venv/Scripts/python -m pytest` (expect only the 9 known AI MissingGreenlet failures) and `cd frontend && npm run test`; record results before touching any file.

**Checkpoint**: Baseline known — no new failures can be blamed on feature 008.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Models, migration, and schemas shared by ALL user stories. No story work before this phase completes.

- [x] T002 [P] Create TicketComment model in `backend/app/models/ticket_comment.py` per data-model.md: `id` BigInteger PK autoincrement; `ticket_id` BigInteger FK→tickets.id (constraint name `fk_ticket_comment_ticket`) NOT NULL; `author_id` BigInteger FK→users.id (`fk_ticket_comment_author`) NOT NULL; `body` Text(5000) NOT NULL; `is_question` Boolean NOT NULL default false; `created_at` DateTime NOT NULL server_default=func.now(); `author` relationship→User lazy="selectin" (mirror `TicketHistory.actor`); `__table_args__: Any` with Index `ix_ticket_comments_ticket_id` (ticket_id), `ix_ticket_comments_ticket_created` (ticket_id, created_at, id), `ix_ticket_comments_author_id` (author_id), plus `{"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}`; NO updated_at, NO update/delete code path (FR-009). Export from `backend/app/models/__init__.py`.
- [x] T003 [P] Create Notification model + NotificationType enum in `backend/app/models/notification.py` per data-model.md: `NotificationType(str, enum.Enum)` with `comment` and `question`; columns `id` BigInteger PK; `recipient_id` BigInteger FK→users.id (`fk_notification_recipient`) NOT NULL; `type` native Enum(NotificationType) NOT NULL; `message` String(200) NOT NULL; `ticket_id` BigInteger FK→tickets.id (`fk_notification_ticket`) NOT NULL; `comment_id` BigInteger FK→ticket_comments.id (`fk_notification_comment`) nullable; `is_read` Boolean NOT NULL default false; `created_at` DateTime NOT NULL server_default=func.now(); `recipient` + `ticket` relationships lazy="selectin"; Index `ix_notifications_recipient_unread` (recipient_id, is_read), `ix_notifications_recipient_created` (recipient_id, created_at, id), `ix_notifications_ticket_id` (ticket_id); InnoDB + utf8mb4 explicit. Export from `backend/app/models/__init__.py`.
- [x] T004 [P] Add `commented = "commented"` member to `HistoryEventType` in `backend/app/models/ticket_history.py` (research D4).
- [x] T005 Create Alembic migration `backend/alembic/versions/0006_ticket_comments_and_notifications.py` (depends T002, T003, T004): upgrade creates `ticket_comments` and `notifications` tables with all indexes/constraint names above and alters `ticket_history.event_type` native enum to include `'commented'` (MySQL MODIFY); downgrade drops `notifications`, drops `ticket_comments`, restores prior enum. Verify: `.venv/Scripts/alembic upgrade head` then `alembic downgrade 0005` then `alembic upgrade head` all succeed (quality gate 3).
- [x] T006 [P] Create Pydantic schemas in `backend/app/schemas/comment.py`: `CommentCreate` with `body: str = Field(min_length=1, max_length=5000)` + field_validator trimming and rejecting blank/whitespace-only (same pattern as `TicketCreate._trim_description` in `backend/app/schemas/ticket.py`), `is_question: bool = False`; `CommentOut` with `model_config = ConfigDict(from_attributes=True)`: `id`, `body`, `is_question`, `author: ActorSummary`, `created_at` (FR-005/FR-007/FR-008).
- [x] T007 [P] Create Pydantic schemas in `backend/app/schemas/notification.py`: `NotificationOut` (from_attributes): `id`, `type: NotificationType`, `message`, `ticket_id`, `comment_id: int | None`, `is_read`, `created_at`; `NotificationListOut`: `items: list[NotificationOut]`, `unread_count: int`; `UnreadCountOut`: `unread_count: int` (contracts/api.md).
- [x] T008 [P] Add `CommentedDetail(BaseModel)` with `comment_id: int` to `backend/app/schemas/ticket.py` and extend `TicketHistoryOut.detail` union to `AiRecommendationDetail | AiFallbackDetail | CommentedDetail | None`; confirm the existing super_admin/Support-Leader AI-detail filter keys off `ai_assigned`/`ai_fallback` event types only so `commented` rows serialize their detail for all viewers (research D4).

**Checkpoint**: Foundation ready — schema migrated, all story work can begin.

---

## Phase 3: User Story 1 — Support member asks a clarifying question (Priority: P1) — MVP

**Goal**: Immutable chronological comment thread on the ticket detail view; any ticket-viewer can post plain-text comments with an optional Question flag (stored + rendered as badge).

**Independent Test**: Log in as an assigned Support member, POST a comment (flagged as question), GET the thread — comment appears chronologically with author name/role, timestamp, and Question badge. Fully functional without US2/US3/US4.

### Tests for User Story 1 (write FIRST, verify FAIL)

- [x] T009 [P] [US1] Write failing unit tests in `backend/tests/unit/test_comment_service.py`: post trims surrounding whitespace from body; blank/whitespace-only body rejected; body > 5000 chars rejected; unknown ticket → 404; ticket without view access → 403 (delegated to `ticket_service.get_ticket`); successful post writes ONE `TicketHistory` row with `event_type=commented`, `actor_id=author.id`, all status/assignee fields NULL, `detail={"comment_id": <new id>}` in the SAME transaction; `list_comments` returns ascending `(created_at, id)` with `author` eagerly loaded; posting works for every allowed role (creator, assignee, scoped leader, support leader, super admin).
- [x] T010 [P] [US1] Write failing integration tests in `backend/tests/integration/test_comments_api.py`: `POST /api/tickets/{id}/comments` → 201 + CommentOut shape (id, body, is_question, author{id, full_name, role}, created_at); `GET` → chronological list; unauthenticated → 401; non-viewer → 403; unknown ticket → 404; blank body and 5001-char body → 422; posted comment appears in `GET /api/tickets/{id}/history` with `event_type="commented"`.

### Implementation for User Story 1

- [x] T011 [US1] Implement `comment_service.py` in `backend/app/services/comment_service.py` (depends T009/T010 failing, T002, T006): `async def post_comment(db, viewer, ticket_id, data: CommentCreate) -> TicketComment` — resolves ticket via `ticket_service.get_ticket(db, viewer, ticket_id)` (FR-002 by construction, research D11), trims body (defense-in-depth with schema), appends `TicketComment`, appends `TicketHistory(event_type=HistoryEventType.commented, actor_id=viewer.id, detail={"comment_id": ...})`, single commit; `async def list_comments(db, viewer, ticket_id) -> list[TicketComment]` — same visibility gate, ordered `.order_by(TicketComment.created_at.asc(), TicketComment.id.asc())`, no pagination (research D9). No update/delete functions exist (FR-009).
- [x] T012 [US1] Add thin endpoints to `backend/app/api/tickets.py` (depends T011): `GET /api/tickets/{ticket_id}/comments` → 200 `list[CommentOut]`; `POST /api/tickets/{ticket_id}/comments` → 201 `CommentOut`; routers stay dependency-wiring only — no role checks inline (Constitution IV); no background task (research D2).

**Checkpoint**: Backend thread works end-to-end; `pytest` green except known baseline.

### Frontend for User Story 1

- [x] T013 Restart backend and run `cd frontend && npm run generate-api`; extend `frontend/src/api/client.ts` with typed comment helpers derived from regenerated `schema.d.ts` — NO hand-written types (Constitution II/IV).
- [x] T014 [US1] Add comment query/mutation hooks to `frontend/src/features/tickets/hooks.ts` (depends T013): `useTicketComments(ticketId)` and `useAddComment(ticketId)` using TanStack Query with list invalidation on success — no `useEffect` fetch loops (Constitution stack rules).
- [x] T015 [US1] Create `frontend/src/features/tickets/CommentThread.tsx` (depends T014): chronological list rendering `body` with preserved line breaks, author as "{full_name} ({role label})", formatted timestamp via `lib/format.ts`, `Badge` for `is_question` comments; composer with textarea, "Mark as question" toggle, `Button` (loading variant while posting); success toast "Comment added" via `useToast`; error toast that does NOT clear entered text (FR-028); `Skeleton` loading state (FR-029); empty state via `EmptyState`.
- [x] T016 [US1] Mount `CommentThread` in `frontend/src/features/tickets/TicketDetail.tsx` below the existing History section (FR-026, research D12).
- [x] T017 [P] [US1] Write component tests in `frontend/src/features/tickets/CommentThread.test.tsx`: renders comments chronologically with author/role/timestamp and question badge; posting shows success toast and clears only on success; failed post preserves textarea content; loading state renders skeleton.

**Checkpoint**: US1 fully functional and independently testable (MVP).

---

## Phase 4: User Story 2 — Ticket creator answers the question (Priority: P1)

**Goal**: Lightweight Q&A semantics: derived `awaiting_response` state on the ticket (expected respondent = creator, or assignee when the creator asked), shown/cleared live on the detail view.

**Independent Test**: With US1 done, Support member posts a question → ticket detail shows `"awaiting_response": true` and the indicator; creator posts ANY plain comment after it → indicator clears. Requires US1 (comments exist), no US3/US4.

### Tests for User Story 2 (write FIRST, verify FAIL)

- [x] T018 [P] [US2] Add failing unit tests (new class) to `backend/tests/unit/test_comment_service.py` for the awaiting computation (FR-013/FR-014/FR-015/FR-016, research D1): support-asked question → respondent is creator; creator reply (plain, unflagged) clears it; leader/bystander reply does NOT clear; creator-asked question → respondent is `assigned_to`; assignee reply clears; multiple outstanding questions → awaiting stays true until each has a respondent reply after it; creator-asked question on UNASSIGNED ticket → never awaiting; ticket with no questions → `awaiting_response` false; "after" ordering uses strict `(created_at, id)` comparison.
- [x] T019 [P] [US2] Add failing integration test to `backend/tests/integration/test_comments_api.py` (or `tests/integration/test_ticket_detail.py`): after support posts a question, `GET /api/tickets/{id}` returns `"awaiting_response": true`; after creator posts a plain comment it returns `false` (SC-005).

### Implementation for User Story 2

- [x] T020 [US2] Implement `compute_awaiting_response(comments, ticket)` (pure function) + wiring in `backend/app/services/comment_service.py`, and add additive field `awaiting_response: bool` to `TicketOut` in `backend/app/schemas/ticket.py`, populated in the ticket detail fetch path (depends T018/T019 failing, T011) — additive, non-breaking (contracts/api.md).

### Frontend for User Story 2

- [x] T021 Restart backend + `npm run generate-api` (picks up `awaiting_response`); surface "Awaiting response" indicator (warning-color `Badge` per research D12) on `frontend/src/features/tickets/TicketDetail.tsx` summary section whenever the fetched ticket has `awaiting_response: true` (FR-014).
- [x] T022 [P] [US2] Add component test to `frontend/src/features/tickets/CommentThread.test.tsx` (or `TicketDetailPage.test.tsx`): indicator renders when ticket data has `awaiting_response: true`, absent when false; creator plain comment in refetched data removes it (mock-driven).

**Checkpoint**: US1 + US2 both work; the full P1 clarification loop is demonstrable (SC-001, SC-005).

---

## Phase 5: User Story 3 — Leader/Admin full read visibility without noise (Priority: P2)

**Goal**: Team Leaders, Support Team Leader, and Super Admin read the entire thread on any ticket within their existing visibility scope and can post; audit history renders comment entries.

**Independent Test**: As a scoped Team Leader who never posted, open a ticket with an active question — full thread with Question badge readable; post works. Requires US1; independent of US2/US4 (bystander notification silence is asserted in US4 where notifications exist).

### Tests for User Story 3 (write FIRST, verify FAIL)

- [x] T023 [P] [US3] Add failing integration tests to `backend/tests/integration/test_comments_api.py` (depends T010 for harness reuse): Dev Team Leader (ticket created by their team member) reads full thread → 200 with the question-flagged comment present; Support Team Leader reads ANY ticket's thread → 200; Super Admin reads any thread → 200; scoped leader POST succeeds (FR-001 — no read-only tier); out-of-scope member (different team, unassigned) GET and POST → 403 with zero comment leakage in the error; leader's posted comment is NOT the expected respondent (no clearing behavior asserted here — semantics live in US2 tests).

### Implementation for User Story 3

- [x] T024 [US3] Add `"commented": "Comment"` entry to the exhaustive `EVENT_LABEL` Record in `frontend/src/features/tickets/TicketDetail.tsx` (depends T004; `tsc --noEmit` fails on the missing key until added — the type gate enforces this task).
- [x] T025 [P] [US3] Add component test in `frontend/src/features/tickets/TicketDetailPage.test.tsx`: History section renders a `commented` entry with the "Comment" label and actor name (mock history data, SC-006 rendering side).

**Checkpoint**: Oversight visibility verified across all roles (SC-002, SC-003 read half, SC-007).

---

## Phase 6: User Story 4 — Participants are notified (Priority: P2)

**Goal**: Notification foundation (previously nonexistent — confirmed new scope) plus the comment triggers: other-participant notifications, distinguishable `question` type, no self/bystander notifications, shell bell + `/notifications` page.

**Independent Test**: Post a plain comment and a question comment as Support member → creator's `GET /api/notifications` shows one `comment` and one distinguishable `question` notification; leader/admin have zero rows; bell count and `/notifications` mark-as-read work. Requires US1 (comments); US4 backend integrates into `post_comment` from T011.

### Tests for User Story 4 (write FIRST, verify FAIL)

- [x] T026 [P] [US4] Write failing unit tests in `backend/tests/unit/test_notification_service.py` (research D3): `recipients_for_comment` matrix — author=creator & assigned → [assignee]; author=assignee → [creator]; author=third-party (leader) → [creator]; author=creator & unassigned → []; author never in result (no self-notification, FR-020); notification `type="question"` iff `is_question` AND recipient is the ticket creator, else `comment` (FR-019); message strings rendered at write time ("New question on your ticket #16" / "New comment on ticket #16"); `mark_read` by non-owner raises 404; `unread_count` counts only `is_read=false`.
- [x] T027 [P] [US4] Write failing integration tests in `backend/tests/integration/test_notifications_api.py`: `GET /api/notifications` returns ONLY the caller's rows, most recent first, with `unread_count` (recipient-scoping — no visibility leak); `POST /api/notifications/{id}/read` → 200 with `is_read=true`, idempotent second call still 200; POST read on ANOTHER user's notification id → 404 (indistinguishable, research D10); `GET /api/notifications/unread-count` → `{"unread_count": n}`; comment post as support creates exactly one notification for creator and ZERO for the watching team leader (FR-021, SC-003); creator comment notifies assignee; question comment produces distinguishable type (SC-004); all endpoints 401 unauthenticated; comment POST still succeeds when recipient computation yields empty (unassigned, FR-022).

### Implementation for User Story 4

- [x] T028 [US4] Implement `backend/app/services/notification_service.py` (depends T026/T027 failing, T003): `recipients_for_comment(ticket, author) -> list[int]`; `create_for_comment(db, comment, ticket)` building rows per D3 (called BEFORE commit — same transaction, FR-031); `list_for_user(db, user)` recent-first with `unread_count`; `mark_read(db, user, notification_id)` owner-scoped 404; `unread_count(db, user)`. Pure DB inserts — no external delivery, so nothing post-commit can fail (FR-032, research D2).
- [x] T029 [US4] Integrate `notification_service.create_for_comment` into `comment_service.post_comment` transaction in `backend/app/services/comment_service.py` (depends T028, T011) — inserted before the single commit.
- [x] T030 [US4] Create router `backend/app/api/notifications.py`: `GET /api/notifications` → 200 `NotificationListOut`; `GET /api/notifications/unread-count` → 200 `UnreadCountOut`; `POST /api/notifications/{notification_id}/read` → 200 `NotificationOut` / 404; register in `backend/app/main.py` (depends T028, T007).

**Checkpoint**: Notification backend green; rerun full `pytest`.

### Frontend for User Story 4

- [x] T031 Restart backend + `cd frontend && npm run generate-api`; extend `frontend/src/api/client.ts` with notification helpers from regenerated types (no hand-written duplicates).
- [x] T032 [US4] Create `frontend/src/features/notifications/hooks.ts` (depends T031): `useNotifications`, `useUnreadCount` (TanStack Query, `refetchInterval: 30_000` per research D8), `useMarkRead` mutation invalidating both list and count queries.
- [x] T033 [US4] Create `frontend/src/components/NotificationBell.tsx` (depends T032): header button with unread-count badge (hidden at 0), links to `/notifications`; mount in the `App.tsx` header next to existing nav (depends T032).
- [x] T034 [US4] Create `frontend/src/features/notifications/NotificationsPage.tsx` (depends T032): most-recent-first list, unread rows visually distinct, per-row "Mark as read" action, each row deep-links to `/tickets/{ticket_id}`; `type` rendered distinctly (`question` vs `comment`) (SC-004 UI side).
- [x] T035 [US4] Register `/notifications` route in `frontend/src/routes.tsx` (authenticated users; declarative path + element per existing table) — URL-routed, refresh-safe primary view (Principle VIII).
- [x] T036 [P] [US4] Write component tests in `frontend/src/features/notifications/NotificationsPage.test.tsx` + bell test: routed identity — navigating to `/notifications` renders the page and browser refresh lands on the same view (Principle VIII gate 6); unread rows distinct; mark-as-read decrements count; bell badge hidden at zero.

**Checkpoint**: US4 independently functional — full feature scope implemented.

---

## Phase 7: Polish & Cross-Cutting Concerns

- [x] T037 Run all quality gates: `cd backend && .venv/Scripts/python -m mypy app` (strict, clean); `npx tsc --noEmit` (strict, clean); full `pytest` (only known AI baseline failures); `npm run test`; verify `/openapi.json` matches contracts/api.md (all 5 new routes + `awaiting_response` + `commented` enum value) — quality gates 1–6.
- [ ] T038 Run `specs/008-ticket-comment-qa/quickstart.md` Scenarios 1–4 end-to-end (backend :8000 + frontend :5173, migrated DB, provisioned users) and record outcomes (SC-001…SC-007).
- [x] T039 [P] Update `CLAUDE.md` architecture section: add feature 008 line to the Features list (comment Q&A + notification foundation) and a short "Notifications & comments" subsection describing `comment_service` visibility reuse and the notification recipient rule — mirrors how features 004/007 are documented.
- [x] T040 Constitution compliance self-review against `.specify/memory/constitution.md`: confirm test-first order was followed per task, no inline role checks in routers (IV), no hand-written duplicate frontend types (II), migration up/downgrade verified (V), new views URL-routed + tests (VIII), no inline forms in list views (IX); record results in the feature checklists folder.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: immediate.
- **Foundational (Phase 2)**: T002/T003/T004/T006/T007/T008 parallelizable; T005 depends on T002–T004; **BLOCKS all stories**.
- **US1 (Phase 3)**: depends on Phase 2. T009/T010 (tests) before T011 → T012; T013 → T014 → T015/T016; T017 parallel with T015/T016.
- **US2 (Phase 4)**: depends on US1 (comments exist). T018/T019 before T020; T021 → T022.
- **US3 (Phase 5)**: depends on US1. T023 (integration tests) and T024/T025 (frontend label) independent of US2/US4.
- **US4 (Phase 6)**: depends on US1 (post_comment exists). T026/T027 before T028 → T029 → T030; frontend chain T031 → T032 → T033/T034/T035 → T036.
- **Polish (Phase 7)**: depends on all stories complete.

### User Story Dependencies

- **US1**: standalone after Foundational — delivers the MVP.
- **US2**: extends US1's comment data with derived state; independently testable once US1 lands.
- **US3**: additive role-coverage tests + one frontend label; independently testable once US1 lands.
- **US4**: notification foundation + integration into US1's post transaction; independently testable once US1 lands. Bystander-silence assertions (FR-021) intentionally live here where notifications exist.

### Within Each User Story

- Tests FIRST — verify each fails for the right reason before implementing.
- Models/schemas (Foundational) → service → endpoint → frontend hooks → components → component tests.
- Regenerate API types after backend endpoint changes; never hand-write types.

### Parallel Opportunities

- Phase 2: T002, T003, T004, T006, T007, T008 all [P].
- US1: T009 ∥ T010; T017 ∥ frontend implementation.
- US2: T018 ∥ T019; T022 ∥ T021.
- US3: T023 ∥ T024 ∥ T025.
- US4: T026 ∥ T027; T036 ∥ T033–T035.
- US2/US3/US4 could be staffed in parallel after US1 (different files; US4 touches `comment_service.post_comment`, US2 touches `comment_service` awaiting computation — coordinate if truly concurrent).

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Phase 1 → Phase 2 (foundation: models, migration 0006, schemas).
2. Phase 3 (US1): thread list/post, history entry, CommentThread UI.
3. **STOP and VALIDATE**: quickstart Scenario 4 (validation/immutability) + T009–T017 green.
4. Usable clarification thread exists — but no awaiting indicator or notifications yet.

### Incremental Delivery

1. US1 (MVP) → validate.
2. US2 → full P1 Q&A loop demonstrable (SC-001, SC-005).
3. US3 → oversight visibility verified (SC-002/003/007).
4. US4 → notifications complete the described behavior (SC-004).
5. Phase 7 gates + quickstart → feature done.

### Notes

- [P] = different files, no dependencies on incomplete tasks.
- Verify tests fail before implementing (Constitution III).
- Commit after each task or logical group (note: repo is currently NOT a git repository — if that is intended, coordinate with the user before committing).
- Avoid: cross-story edits to the same function without coordination (`post_comment` is touched by US4; awaiting computation by US2).
