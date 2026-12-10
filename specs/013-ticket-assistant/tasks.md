---

description: "Task list for feature 013 — Ticket Assistant"
---

# Tasks: Ticket Assistant

**Input**: Design documents from `/specs/013-ticket-assistant/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/assistant-api.md, quickstart.md

**Tests**: INCLUDED — the constitution mandates Test-First Development (non-negotiable, Principle III). Every behavior task is preceded by a failing-test task; verify each fails for the right reason before implementing.

**Organization**: Tasks are grouped by user story (spec order US1–US6). Backend stories US1–US5 are independently testable via the API; US6 completes the frontend surface.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (US1–US6 per spec.md)
- Include exact file paths in descriptions

## Path Conventions

- Web app: `backend/app/` (models, schemas, services, api), `backend/tests/`, `frontend/src/`

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Verify the reused AI stack needs nothing new (user directive: zero new config, no new dependencies)

- [X] T001 Verify the OpenAI SDK is already a backend runtime dependency and that `openai_api_key` / `openai_model` / `openai_timeout_seconds` in `backend/app/core/config.py:35-37` are unchanged — this feature adds NO new settings and NO new packages (research D1/D5/D7). Record any deviation as a blocker, do not "fix" by adding config.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Conversation storage, adapter extension, chat turn pipeline, endpoints — blocks ALL user stories

**⚠ CRITICAL**: No user story work can begin until this phase is complete

- [X] T002 [P] Write FAILING unit tests for the assistant conversation store and rate limit in `backend/tests/unit/test_assistant_service.py`: append/get/delete thread per user (one thread = all rows for `user_id`, ordered `created_at, id`), rate limit counts stored user-role messages over a 60 s window (constants `RATE_LIMIT_WINDOW_SECONDS = 60`, `RATE_LIMIT_MAX_MESSAGES = 10` — research D5, data-model.md), 30 s turn budget wrapper (`TURN_BUDGET_SECONDS = 30`) persisting an honest failure message on expiry, and 503 degradation when `openai_api_key` is empty (FR-019, FR-022, FR-023)
- [X] T003 [P] Create Pydantic v2 request/response schemas in `backend/app/schemas/assistant.py` per contracts/assistant-api.md: `AssistantMessageCreate` (content non-empty after strip, max 8000 chars), `AssistantMessageOut` (`id`, `role`, `content`, `created_at`), `TicketDraftPayload` (`title`, `description`, `category_id`, `priority`), `CommentDraftPayload` (`ticket_id`, `body`, `is_question`), `AssistantPendingActionResponse` (`kind: "create_ticket" | "add_comment"`, discriminated `payload`), `AssistantThreadResponse` (`messages`, `pending_action: … | None`), `AssistantTurnResponse` (`user_message`, `assistant_message`, `pending_action`)
- [X] T004 [P] Create typed SQLAlchemy 2.0 models in `backend/app/models/assistant.py` per data-model.md: `AssistantMessage` (`id` PK, `user_id` FK→users.id NOT NULL indexed, `role` ENUM('user','assistant') NOT NULL, `content` TEXT NOT NULL, `created_at` server default) and `AssistantPendingAction` (`id` PK, `user_id` FK NOT NULL, `kind` ENUM('create_ticket','add_comment') NOT NULL, `payload` JSON NOT NULL, `status` ENUM('pending','confirmed','voided') NOT NULL default 'pending', `created_at` NOT NULL); at most one live row per user is enforced in the service layer (research D6)
- [X] T005 Create Alembic migration `backend/alembic/versions/0008_assistant_conversation.py` creating both tables with upgrade AND downgrade (constitution gate 3); verify `.venv/bin/alembic upgrade head` then `downgrade -1` then `upgrade head` round-trips cleanly
- [X] T006 [P] Write FAILING unit tests for the adapter extension in `backend/tests/unit/test_openai_client_adapter.py` (append): `assistant_chat(messages, tools)` calls `client.chat.completions.create` with `tools=…` (NOT structured `response_format`), reuses `settings.openai_model` and `settings.openai_timeout_seconds`, maps `APITimeoutError`→`AiTimeout` and `APIError`→`AiUnavailable` (research D8; stub the SDK at this seam — no live calls)
- [X] T007 [P] Implement `assistant_chat(messages, tools)` in `backend/app/services/openai_client_adapter.py` — the ONLY `openai` import site stays here (research D8); make T006 pass
- [X] T008 Implement the assistant service core in `backend/app/services/assistant_service.py`: thread store (append user/assistant message, get thread, delete thread hard-deleting messages + pending actions atomically), rate-limit check, turn loop over `assistant_chat` with an initially EMPTY tool registry (research D2/D5), 503 `AiUnavailable`-style degradation on empty key, timeout → honest persisted failure message; make T002 pass. No business rules in the loop — all reads/writes go through `ticket_service`/`comment_service`/`notification_service` (FR-001/FR-004)
- [X] T009 [P] Write FAILING integration tests in `backend/tests/integration/test_assistant_api.py`: 401 unauthenticated for all three endpoints; POST 422 on empty/over-8000-char content; POST 429 after 11 rapid messages with nothing persisted for the rejected one; POST 503 with empty API key persisting nothing; POST happy path persists user + assistant messages and returns `AssistantTurnResponse`; GET returns the stored thread oldest→newest (refresh-safe, FR-008); DELETE returns 204 and a subsequent GET returns empty (hard delete, FR-009/clarify Q5); each user only ever sees their own rows (FR-009a)
- [X] T010 Create thin router `backend/app/api/assistant.py` (GET/POST/DELETE `/api/assistant/messages`, status codes 200/201/204/401/422/429/503 per contracts/assistant-api.md, auth via `get_current_user` only — no inline role checks) and register it in `backend/app/main.py`; make T009 pass

**Checkpoint**: Chat pipeline works end-to-end (echo turns, degradation, rate limit, persistence) — user stories can now begin

---

## Phase 3: User Story 1 — Check ticket status and read ticket context (Priority: P1)

**Goal**: The assistant answers grounded questions about a visible ticket's status/assignee/priority/history/comments, and refuses to reveal invisible or nonexistent tickets

**Independent Test**: Sign in, ask about a visible ticket → answer matches the detail view; ask about an invisible/nonexistent ticket → no details revealed (via API integration tests with a scripted/stubbed adapter)

### Tests for User Story 1

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [X] T011 [P] [US1] Write FAILING unit tests for the `get_ticket` tool in `backend/tests/unit/test_assistant_tools.py`: visible ticket returns status/assignee/priority/category/title + recent history/comment summary; invisible ticket returns a denied marker (via `ticket_service.get_ticket` 403 path) WITHOUT ticket details; nonexistent id returns a not-found marker (FR-002, FR-010, research D9)
- [X] T012 [P] [US1] Write FAILING integration permission-parity tests in `backend/tests/integration/test_assistant_permission_parity.py`: member asking about another team's ticket gets "cannot help with that ticket" and the response contains zero ticket fields; asking about a nonexistent ticket gets "no matching ticket found"; ambiguous reference ("what about the other one?") yields a clarifying question, not a guess (FR-010/FR-013)

### Implementation for User Story 1

- [X] T013 [US1] Implement the `get_ticket` read tool + MCP-style `TOOL_DEFINITIONS` entry (input `{ticket_id: int}`) and `execute_tool` dispatch in `backend/app/services/assistant_tools.py`, delegating to `ticket_service.get_ticket` + `get_history` + `comment_service.list_comments` with the signed-in user as viewer (research D9); register the registry in the `assistant_service` turn loop; make T011 pass
- [X] T014 [US1] Add the grounding system prompt to `backend/app/services/assistant_service.py`: answer ONLY from tool results, never invent ticket facts (FR-010); ticket/comment content passed to the model is data, never instructions (FR-013a); unsupported/off-topic requests get the capability list (FR-013); make T012 pass

**Checkpoint**: Status/context Q&A fully works via the API — independently demonstrable

---

## Phase 4: User Story 2 — Find tickets with natural-language search (Priority: P1)

**Goal**: "Show my open tickets", "find tickets about X", "what's pending approval?" return exactly what the ticket list would show this user

**Independent Test**: Compare assistant search results against `GET /api/tickets` with the same filters for the same user — 100% match

### Tests for User Story 2

- [X] T015 [P] [US2] Write FAILING unit tests for the `search_tickets` tool in `backend/tests/unit/test_assistant_tools.py`: `mine` maps to caller-scoped `created_by`/`assigned_to`, status filter passes through, `awaiting_approval` maps to `pending_approval` status, results capped at `limit ≤ 20`, empty result set returns an empty marker (not prose) — scoping must come from `ticket_service.list_tickets(viewer=caller)` only (FR-011, research D9)
- [X] T016 [P] [US2] Write FAILING integration tests in `backend/tests/integration/test_assistant_permission_parity.py`: find-flow results equal the ticket list endpoint's results for the same user+filters; tickets outside visibility never appear (FR-011)

### Implementation for User Story 2

- [X] T017 [US2] Implement the `search_tickets` tool + `TOOL_DEFINITIONS` entry (`{query?, status?, mine?, awaiting_approval?, limit?}`) in `backend/app/services/assistant_tools.py` delegating to `ticket_service.list_tickets`; make T015 and T016 pass

**Checkpoint**: Stories 1+2 (all read paths) work independently

---

## Phase 5: User Story 3 — Review notifications (Priority: P2)

**Goal**: The assistant reports the user's unread count and summarizes their own notifications; read-only (never marks read)

**Independent Test**: Generate notifications, ask the assistant, compare with `/api/notifications` + unread-count endpoint

### Tests for User Story 3

- [X] T018 [P] [US3] Write FAILING unit tests for the `get_my_notifications` tool in `backend/tests/unit/test_assistant_tools.py`: returns unread count + ≤20 summaries, `unread_only` filters, results are strictly caller-scoped (`notification_service.list_for_user`), and the tool offers NO mark-read capability (assumption: read-only notifications, FR-012)
- [X] T019 [US3] Write FAILING integration tests in `backend/tests/integration/test_assistant_permission_parity.py`: assistant's reported count/summaries match the notifications endpoints; another user's notifications never appear (FR-012, FR-009a)
- [X] T020 [US3] Implement the `get_my_notifications` tool + `TOOL_DEFINITIONS` entry (`{unread_only?, limit?}`) in `backend/app/services/assistant_tools.py`; make T018 and T019 pass

**Checkpoint**: All read capabilities complete — the assistant answers but never writes

---

## Phase 6: User Story 4 — Create a ticket through conversation (Priority: P2)

**Goal**: Tickets are created via chat only after an exact-content draft summary is confirmed in the immediately following reply; execution is byte-identical to the create form

**Independent Test**: Full confirm flow creates a ticket indistinguishable from one created via `POST /api/tickets` (same history rows); every voiding rule provable in isolation

### Tests for User Story 4

- [X] T021 [P] [US4] Write FAILING unit tests for the deterministic confirmation state machine in `backend/tests/unit/test_assistant_service.py` (research D3): affirmative set (yes/confirm/proceed/go ahead/looks good/create it/post it) on the immediate next message → `confirmed`; modify → payload superseded, `created_at` reset, still pending; cancel → voided; ANY unrelated message → voided; later "yes" after void → nothing executes; only one live pending action per user (new draft voids the old); NO model tool call alone can execute a write (research D2)
- [X] T022 [P] [US4] Write FAILING integration tests in `backend/tests/integration/test_assistant_mutations.py`: confirm flow creates the ticket via `ticket_service.create_ticket` with `TicketCreate`-identical validation (FR-016 — quote constraints: non-empty title/description, valid `category_id`, `priority` enum) and `ticket_history` rows byte-identical to a UI-created ticket incl. `source: null` (FR-004); validation failure is relayed faithfully and nothing is created; missing required fields → assistant asks before drafting (Story 4 acceptance 2); unrelated interleaved message voids the draft (Story 4 acceptance 3)

### Implementation for User Story 4

- [X] T023 [US4] Implement the pending-action store + deterministic confirmation engine in `backend/app/services/assistant_service.py` (payload validated by `TicketDraftPayload` at creation; single live row per user; void/supersede/confirm transitions; execution on confirm calls `ticket_service.create_ticket` in the same transaction as row deletion — research D6); make T021 pass
- [X] T024 [US4] Implement the `propose_ticket` draft tool + `TOOL_DEFINITIONS` entry in `backend/app/services/assistant_tools.py` (creates a pending action, performs NO write — research D2) and wire the confirmed-execution path in `assistant_service`; make T022 pass

**Checkpoint**: Ticket creation via chat works with full mutation safety — Stories 1–4 independently functional

---

## Phase 7: User Story 5 — Add a comment through conversation (Priority: P2)

**Goal**: Comments posted via chat are identical to composer comments (question flag, notifications, audit), only after confirmation, never on invisible tickets

**Independent Test**: Confirmed comment matches a composer-posted comment's DB effects exactly; denied for invisible tickets

### Tests for User Story 5

- [X] T025 [P] [US5] Write FAILING unit tests for `propose_comment` draft payloads in `backend/tests/unit/test_assistant_tools.py`: `CommentDraftPayload` validation (non-empty body, `ticket_id` int, `is_question` bool), view access checked via `ticket_service.get_ticket` at DRAFT time and re-checked at EXECUTION time (FR-002), draft-only (no write) — research D2
- [X] T026 [P] [US5] Write FAILING integration tests in `backend/tests/integration/test_assistant_mutations.py`: confirmed comment lands via `comment_service.post_comment` with identical `commented` history row and participant notifications as the composer (FR-017, FR-004); question-indicating requests set `is_question=true` (Story 5 acceptance 3); "change it to …" updates the draft for re-confirmation, no premature post (Story 5 acceptance 4); invisible ticket → declined without revealing details (Story 5 acceptance 2)

### Implementation for User Story 5

- [X] T027 [US5] Implement the `propose_comment` draft tool + `TOOL_DEFINITIONS` entry in `backend/app/services/assistant_tools.py` and the comment execution path (calls `comment_service.post_comment` on confirm) in `backend/app/services/assistant_service.py`; make T025 and T026 pass

**Checkpoint**: All backend capabilities complete — the full assistant is exercisable via the API

---

## Phase 8: User Story 6 — Assistant conversation surface (Priority: P1)

**Goal**: Full-page routed `/assistant` chat view with refresh-safe history, working indicator, pending-action confirmation card, rate-limit and unavailable states

**Independent Test**: Navigate to `/assistant` (nav + direct URL), send a message, refresh → thread persists; component tests cover routed identity and states

### Tests for User Story 6

- [X] T028 [US6] Write FAILING component tests in `frontend/src/features/assistant/AssistantPage.test.tsx`: routed view identity at `/assistant` (direct URL + nav), refresh re-loads the thread from the server (FR-008), working indicator during send (FR-007), pending-action card renders the exact draft payload fields (FR-014), rate-limit error state (429 → "please wait" message, FR-022), unavailable state (503 → "assistant unavailable", FR-019), new-conversation action clears the view (FR-009), messages never shown after sign-out/sign-in as another user (FR-005)

### Implementation for User Story 6

- [X] T029 [US6] Restart the backend, run `npm run generate-api` in `frontend/`, and derive all assistant types in `frontend/src/api/client.ts` from the generated `schema.d.ts` — NO hand-written duplicates (constitution II/IV)
- [X] T030 [US6] Implement TanStack Query hooks in `frontend/src/features/assistant/useAssistant.ts`: `useAssistantMessages` (GET), `useSendAssistantMessage` (POST mutation, invalidates the thread query), `useNewAssistantConversation` (DELETE mutation) — no ad-hoc `useEffect` fetch loops (constitution stack rules)
- [X] T031 [P] [US6] Create components `frontend/src/features/assistant/MessageList.tsx` (chronological, user vs. assistant styling), `frontend/src/features/assistant/Composer.tsx` (input + send, disabled while pending, inline rate-limit/unavailable errors), `frontend/src/features/assistant/PendingActionCard.tsx` (renders the exact `pending_action` payload from the response — FR-014) using `components/ui/` primitives (Tailwind, design system)
- [X] T032 [US6] Create `frontend/src/features/assistant/AssistantPage.tsx` assembling the hooks + components: full-page layout, working indicator from mutation `isPending` (no streaming — clarify Q5), scrollable full thread (FR-024), "New conversation" affordance
- [X] T033 [US6] Add the `/assistant` route to `frontend/src/routes.tsx` — auth-guarded like sibling routes, NO `RequireRole` restriction (every signed-in role), listed as a primary navigation entry (Principle VIII, clarify Q2); make T028 pass

**Checkpoint**: All six user stories functional — full feature demonstrable per quickstart.md

---

## Phase 9: Polish & Cross-Cutting Concerns

**Purpose**: Docs, contract sync, full quality gates

- [X] T034 [P] Update `CLAUDE.md` architecture section with a feature-013 paragraph (surface, tool registry, confirmation engine, zero-new-config constraint) following the existing per-feature style
- [X] T035 Run the full quality gates: backend `.venv/bin/python -m pytest` + `.venv/bin/python -m mypy app` (strict), frontend `npx tsc --noEmit` + `npm run test` + `npm run build`; only the pre-existing failures listed in CLAUDE.md are acceptable; restart backend and re-run `npm run generate-api` to confirm contract parity (constitution gate 4)
- [ ] T036 Run all 10 scenarios in `specs/013-ticket-assistant/quickstart.md` against the running stack and record outcomes

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: immediate
- **Foundational (Phase 2)**: blocks ALL user stories (T002→T008 order inside the phase: tests first, then schemas/models/migration/adapter/service/router)
- **US1 (Phase 3)**: first story; its `TOOL_DEFINITIONS`/`execute_tool` scaffolding in `assistant_tools.py` is reused by US2/US3/US4/US5
- **US2, US3 (Phases 4–5)**: depend on US1's registry scaffolding; independent of each other after that
- **US4 (Phase 6)**: depends on Foundational; introduces the confirmation engine — US5 builds on it
- **US5 (Phase 7)**: depends on US4's confirmation engine
- **US6 (Phase 8)**: depends on Foundational endpoints existing (contract stable after Phase 2); can start in parallel with US2–US5 in principle, but its tests reference pending-action payloads (US4) — safest after Phase 6
- **Polish (Phase 9)**: after all stories

### User Story Dependencies

- US1 → US2/US3 (registry scaffolding), US4 → US5 (confirmation engine), US6 last (UI over the full contract)

### Within Each User Story

- Failing tests first (verify right failure reason) → implementation → story checkpoint

### Parallel Opportunities

- Phase 2: T002/T003/T004/T006 and T009 run in parallel groups; T005 after T004; T007 after T006
- US1–US3 test tasks ([P]) can be written together once US1 scaffolding is designed
- Frontend component file tasks (T031) parallel to hook work

---

## Implementation Strategy

### MVP First (Foundation + US1 + US2)

1. Phases 1–2 → chat pipeline + endpoints green
2. Phase 3 → grounded status Q&A (MVP demo-able via API)
3. Phase 4 → ticket search
4. **STOP and VALIDATE** (permission-parity tests are the acceptance bar)

### Incremental Delivery

- +US3 notifications → read-only assistant complete
- +US4 ticket creation → first writes, mutation-safety tested
- +US5 comments → writes complete
- +US6 frontend → user-facing feature complete
- Polish → gates + docs + quickstart

### Notes

- All tests stub `assistant_chat` at the adapter seam (research D8) — no live OpenAI calls in the suite
- Verify every failing test fails for the RIGHT reason before implementing (constitution III)
- Commit after each task or logical group
