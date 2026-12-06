# Tasks: AI-Based Ticket Assignment

**Input**: Design documents from `/specs/004-ai-ticket-assignment/`

**Prerequisites**: plan.md (required), spec.md (required), research.md, data-model.md, contracts/api.md, quickstart.md — all present

**Tests**: INCLUDED — Constitution Principle III (Test-First, non-negotiable) requires failing tests written before every behavior; each story phase starts with its test tasks ("write first — verify they fail"). All AI behavior is stubbed via the adapter seam; no live OpenAI calls in any test (research D9).

**Organization**: Tasks grouped by user story: US1 auto-assignment (P1), US2 fallback (P1), US3 override traceability (P2), US4 recommendation visibility (P3).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (US1–US4)
- Exact file paths included in every description

## Path Conventions

Web app (existing repo layout from 001–003): `backend/app/…`, `backend/tests/…`, `frontend/src/features/tickets/…`

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Dependency and configuration plumbing needed by every story

- [X] T001 [P] Add `openai>=1.40` to `dependencies` in backend/pyproject.toml (research D1); add a `[tool.mypy.overrides]` entry for `openai.*` with `ignore_missing_imports = true` only if mypy demands it; run `uv sync` (or `pip install -e .`) and confirm `python -c "import openai"` works
- [X] T002 [P] Add typed settings to backend/app/core/config.py: `openai_api_key: str = ""`, `openai_model: str = "gpt-4.1-mini"`, `openai_timeout_seconds: float = 10.0` (research D8); document the three env var names in `.env.example` with a comment that an empty key disables the AI flow

**Checkpoint**: `import openai` works; settings load with defaults; no behavior change anywhere (empty key = 003 behavior)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Persistence + schema contracts every story builds on. MUST complete before any user story.

**⚠ CRITICAL**: No user story work can begin until this phase is complete

> Write the failing schema tests FIRST (T003), then implement (T004–T007).

- [X] T003 [P] Write failing unit tests for the new Pydantic schemas in backend/tests/unit/test_ai_recommendation_schemas.py: valid `RecommendationResponse` parses; `confidence=1.5` and `confidence=-0.1` rejected (constraint verbatim: "float, ge=0, le=1"); empty `reasoning` rejected (constraint verbatim: "1–1500 chars"); `ranked_alternatives` with >10 entries rejected (constraint verbatim: "0–10 entries"); `AiFallbackDetail` accepts every `AiFallbackReason` value (`disabled`, `unavailable`, `timeout`, `invalid_response`, `no_active_members`, `candidate_not_eligible`, `rule_disqualified`) and rejects anything else; verify each test FAILS (module doesn't exist yet)
- [X] T004 [P] Create backend/app/schemas/ai_recommendation.py with `RankedMember` (`member_id: int`, `confidence: float ge=0 le=1`, `reason: str 1..500`), `RecommendationResponse` (`recommended_member_id: int`, `confidence: float ge=0 le=1`, `reasoning: str 1..1500`, `ranked_alternatives: list[RankedMember]` max 10), `AiInputsSummary` (`category_name: str`, `description_excerpt: str 200 chars max`, `profiles_provided: int`), `AiRecommendationDetail` (`model: str`, `recommended_member_id: int`, `confidence: float`, `reasoning: str`, `ranked_alternatives`, `inputs_summary: AiInputsSummary`), `AiFallbackReason` str-enum, `AiFallbackDetail` (`reason: AiFallbackReason`, `model: str | None = None`) — exactly per data-model.md; make T003 pass
- [X] T005 [P] Extend backend/app/models/ticket_history.py: add `ai_assigned` and `ai_fallback` to `HistoryEventType`; make `actor_id: Mapped[int | None]` (nullable FK, constraint from migration table in data-model.md); add `detail: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)`; no other changes
- [X] T006 Create Alembic migration backend/alembic/versions/0004_ai_assignment_history.py (depends T005): UP — alter `event_type` enum to add `ai_assigned`/`ai_fallback` (native MySQL ENUM(20), additive), alter `actor_id` to nullable, add nullable `detail` JSON column; DOWN — remove `detail`, restore `actor_id NOT NULL` after deleting rows where `actor_id IS NULL`, restore the 003 enum value set; verify `alembic upgrade head` then `downgrade -1` then `upgrade head` all succeed against the dev database
- [X] T007 Extend `TicketHistoryOut` in backend/app/schemas/ticket.py (depends T004): add optional `detail: AiRecommendationDetail | AiFallbackDetail | None = None` (serialized None for unprivileged viewers — the role filtering itself is T024 in US4; OpenAPI must document it as optional per contracts/api.md); regenerate nothing yet — OpenAPI regen happens in US4

**Checkpoint**: Migration up/down/up clean; schemas validate per data-model.md constraints; 003 behavior unchanged (all existing tests still green)

---

## Phase 3: User Story 1 — Ticket is auto-assigned to the best-matched Support member (Priority: P1) 🎯 MVP

**Goal**: A ticket reaching the assignment stage (OPEN, unassigned) gets assigned to the AI's top candidate with the full recommendation in history — no human action (FR-001/002/005/007)

**Independent Test**: With two active Support members with distinct skill profiles and a stubbed adapter returning a recommendation, creating a ticket whose description matches one member's profile auto-assigns that member and records an `ai_assigned` history entry with model/confidence/reasoning/alternatives/inputs_summary (spec US1 acceptance scenarios 1–5)

### Tests for User Story 1 (write first — verify they FAIL)

- [X] T008 [P] [US1] Write failing unit tests for the OpenAI adapter in backend/tests/unit/test_openai_client_adapter.py with a stubbed SDK: happy path returns a parsed `RecommendationResponse`; SDK timeout raises `AiTimeout`; connectivity/API error raises `AiUnavailable`; refusal/unparseable content raises `AiInvalidResponse`; settings values (model, timeout) are actually used
- [X] T009 [P] [US1] Write failing unit tests for the assignment service happy path in backend/tests/unit/test_ai_assignment_service.py: `run_for_ticket` gathers all active Support members with skill/bio profiles into the request (FR-001); a valid recommendation assigns the recommended member; `ai_assigned` history entry written with `actor=None` and full `AiRecommendationDetail` (FR-007); ticket already assigned or not open → no assignment, no history entry (FR-008)
- [X] T010 [P] [US1] Write failing integration test SC-001 journey in backend/tests/integration/test_ai_assignment.py: stub adapter → create no-approval ticket as Team Member → response returns immediately with `assigned_to: null` → ticket ends assigned to the recommended member with `ai_assigned` entry in `GET /api/tickets/{id}/history`; same flow after approving a PENDING_APPROVAL ticket (spec US1 scenario 2)

### Implementation for User Story 1

- [X] T011 [US1] Implement backend/app/services/openai_client_adapter.py (research D1/D3): `AsyncOpenAI(api_key=settings.openai_api_key, timeout=settings.openai_timeout_seconds)`; `recommend(category_name, description, candidates) -> RecommendationResponse` using `chat.completions.parse(response_format=RecommendationResponse, temperature=0, model=settings.openai_model)`; map SDK exceptions to typed errors `AiTimeout` / `AiUnavailable` / `AiInvalidResponse`; this module is the ONLY import site of `openai`; make T008 pass
- [X] T012 [US1] Implement `run_for_ticket(ticket_id)` in backend/app/services/ai_assignment_service.py (depends T011): own `AsyncSession`; load ticket + category; gather active Support members with profiles (no members → leave for US2, but raise/skip cleanly today); build candidate list (id, name, skills, years_experience, bio); call adapter; persist via `ticket_service.assign_ticket_ai`; re-validate status=open + unassigned under `ticket_service._lock_ticket` before assigning (FR-008, research D4/D7); make T009 pass
- [X] T013 [US1] Add `assign_ticket_ai(db, ticket_id, recommendation) -> None` to backend/app/services/ticket_service.py (depends T005/T012): row-lock, re-validate status `open` + `assigned_to is None` inside the lock; set `assigned_to`; `_add_history` extended to accept `actor=None` writing event `ai_assigned` with `new_assignee_id` and `detail` = `AiRecommendationDetail` payload (incl. `inputs_summary`); commit; exactly one transaction (research D5)
- [X] T014 [US1] Wire the trigger in backend/app/api/tickets.py (depends T012): after `create_ticket` (category without approval → status open, unassigned) and after `approve_ticket`, enqueue `BackgroundTask(ai_assignment_service.run_for_ticket, ticket.id)`; skip enqueue entirely when `settings.openai_api_key == ""` (research D8); response path and payload unchanged (contracts/api.md)
- [X] T015 [US1] Verify T008–T010 pass; run full backend test suite + `mypy` strict — all green, no regression in existing 003 tests

**Checkpoint**: US1 fully works: matching ticket → auto-assigned with auditable `ai_assigned` entry, creation never blocked. Stubbed e2e = spec US1 scenarios 1–5.

---

## Phase 4: User Story 2 — Assignment survives AI service failure via manual fallback (Priority: P1)

**Goal**: Every AI failure mode degrades to an `ai_fallback` history entry and leaves the ticket OPEN/unassigned in the manual flow — nothing blocks, nothing errors to the creator (FR-003/004/013/014/015)

**Independent Test**: Stub the adapter to raise each typed error (or return an invalid/uneligible recommendation) → ticket still created OPEN, assignable manually via 003 endpoint, history shows `ai_fallback` with the correct reason (spec US2 acceptance scenarios 1–4)

### Tests for User Story 2 (write first — verify they FAIL)

- [X] T016 [P] [US2] Extend backend/tests/unit/test_ai_assignment_service.py with failing fallback tests: adapter raises `AiUnavailable` → entry `ai_fallback(reason="unavailable")`; raises `AiTimeout` → `timeout`; raises `AiInvalidResponse` → `invalid_response`; recommendation names a non-Support/inactive member → `candidate_not_eligible` (FR-004); zero active Support members → `no_active_members` and no adapter call; empty API key → `disabled` and no adapter call (research D5/D8 reason list is exhaustive)
- [X] T017 [P] [US2] Extend backend/tests/integration/test_ai_assignment.py with failing SC-003/SC-006 tests: stub adapter raising for a created ticket → creator response normal (no 4xx/5xx), `status=open`, `assigned_to=null`; Super Admin `POST /api/tickets/{id}/assign` still succeeds; history shows creation + `ai_fallback` entries; `detail.reason` correct per mode

### Implementation for User Story 2

- [X] T018 [US2] Implement fallback recording in backend/app/services/ai_assignment_service.py (depends T016): wrap the adapter call; on every failure/skip write `ai_fallback` history via a new `ticket_service.record_ai_fallback(db, ticket_id, detail)` (actor=None, `detail`=`AiFallbackDetail`); map reasons exactly per data-model.md; no exceptions escape `run_for_ticket` (FR-013)
- [X] T019 [US2] Implement the skip paths in backend/app/services/ai_assignment_service.py: empty key / zero active members short-circuit before any adapter call with reasons `disabled` / `no_active_members`; candidate eligibility re-check inside the lock queries active + Support team fresh (research D7) and falls back with `candidate_not_eligible`; make T016–T017 pass; run full suite + mypy

**Checkpoint**: US1 + US2 both work: AI failure in any mode leaves a manually assignable ticket with a recorded reason. Spec US2 scenarios 1–4 pass.

---

## Phase 5: User Story 3 — Humans can override the AI's choice, fully traceably (Priority: P2)

**Goal**: Super Admin / Support Team Leader reassignment of an AI-assigned ticket appends `reassigned` while the original `ai_assigned` stays untouched and immutable (FR-009/010/011 — Principle VII auditability)

**Independent Test**: AI-assign a ticket (stubbed), reassign as Leader via the existing 003 endpoint, then assert history = `ai_assigned` (detail intact) followed by `reassigned` with actor/timestamp/prev/new (spec US3 acceptance scenarios 1–4)

### Tests for User Story 3 (write first — verify they FAIL)

- [X] T020 [P] [US3] Write failing integration test backend/tests/integration/test_ai_override_audit.py (constitution-mandated auditability test): create → `ai_assigned` to member A (stubbed) → Leader reassigns to member B via `POST /api/tickets/{id}/assign` → `GET history` shows exactly the two entries in order with `ai_assigned.detail` unchanged and `reassigned` carrying actor, `previous_assignee` A, `new_assignee` B; second test: Super Admin override behaves identically; third test: a plain Team Member attempting the override gets 403 (FR-009); also assert no API mutates/deletes either entry (FR-011 — immutability is structural; the test documents it)

### Implementation for User Story 3

- [X] T021 [US3] Make the 003 override path work untouched on AI-assigned tickets in backend/app/services/ticket_service.py (depends T013): verify `assign_ticket` (human) passes with `assigned`/`reassigned` events unchanged and does NOT touch the `ai_assigned` row; adjust `_add_history` typing for nullable actor only where the AI path needs it — human paths keep `actor` required; make T020 pass; run full suite + mypy

**Checkpoint**: Override fully auditable — the constitution's Principle VII review requirement (a) and (b) both demonstrated by test.

---

## Phase 6: User Story 4 — Team Leader and Super Admin see why the AI chose (Priority: P3)

**Goal**: Privileged viewers see recommendation details (`detail` payload); plain Team Members / Support members see standard history with `detail: null` (FR-016/FR-017)

**Independent Test**: Same ticket, three viewers via `GET /api/tickets/{id}/history`: Super Admin and Support Team Leader receive non-null `detail`; Team Member receives `detail: null` (spec US4 acceptance scenarios 1–4)

### Tests for User Story 4 (write first — verify they FAIL)

- [X] T022 [P] [US4] Write failing integration test backend/tests/integration/test_ai_detail_visibility.py: stubbed `ai_assigned` ticket → leader/admin history responses contain full `AiRecommendationDetail` fields; team-member and assigned-member responses have `detail: null` (and the OpenAPI schema marks it optional); `ai_fallback` entries follow the same rule (contracts/api.md)
- [X] T023 [P] [US4] Write failing frontend component test in frontend/src/features/tickets/TicketDetail.test.tsx: entry with `event_type: "ai_assigned"` renders an AI recommendation panel (model, confidence, reasoning) when `detail` present; renders nothing AI-specific when `detail` is null; `ai_fallback` renders a "manual assignment available" notice with the reason (contracts/api.md frontend contract)

### Implementation for User Story 4

- [X] T024 [US4] Implement server-side role filtering in backend/app/api/tickets.py + backend/app/services/ticket_service.py `get_history` path (depends T007): serialize `detail` only when viewer is `super_admin` or Support Team Leader (reuse `_is_support_leader`), else `None` (research D6); make T022 pass
- [X] T025 [US4] Regenerate frontend types: run `npm run generate-api` in frontend/ so `src/api/schema.d.ts` picks up `detail` and the new event types — no hand-written duplicates (Constitution II)
- [X] T026 [US4] Render AI entries in frontend/src/features/tickets/TicketDetail.tsx (depends T025): `ai_assigned` row ("Assigned by AI") + recommendation panel when `detail` present; `ai_fallback` notice with reason; Tailwind styling consistent with existing history timeline; make T023 pass

**Checkpoint**: All four user stories work. `npm run generate-api` + component tests green.

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Gates and end-to-end validation across all stories

- [X] T027 [P] Verify full quality gates: backend `pytest` (whole suite) + `mypy` strict clean; frontend `npm run test` + `npm run build` (tsc --noEmit) clean — constitution Development Workflow gates 1–4
- [X] T028 Verify migration robustness once more against a populated database: `alembic upgrade head` on a DB with 003 history rows preserves every existing entry; downgrade removes only this feature's rows (per T006 policy)
- [X] T029 Run quickstart.md Scenario A (offline pytest set) and, if an `OPENAI_API_KEY` is available, Scenarios B–D live; otherwise record "live scenarios pending key" as the known follow-up

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: no dependencies — T001/T002 parallel, start immediately
- **Foundational (Phase 2)**: depends on Phase 1 — BLOCKS all user stories (T004→T007 schema chain; T005→T006 model→migration chain; T003 parallel before T004)
- **US1 (Phase 3)**: depends on Phase 2 — delivers the MVP
- **US2 (Phase 4)**: depends on US1's service/adapter existing (T011/T012) — the fallback tests extend US1's files
- **US3 (Phase 5)**: depends on T013 (`ai_assigned` path must exist to be overridden)
- **US4 (Phase 6)**: depends on T013 (entries with `detail` must exist); frontend tasks depend on backend filtering (T024) for the regenerated types (T025)
- **Polish (Phase 7)**: depends on all desired stories

### User Story Dependencies

- US1 → US2 → US3 → US4 in practice (they extend the same service/files), but each has its own checkpoint and independent test criteria; US3 and US4 could start in parallel once US1 lands if staffed (different test files; T021 touches only `ticket_service`, T024 touches api/schemas)

### Within Each User Story

- Tests first (TDD: verify FAIL) → implementation → full-suite + mypy checkpoint

### Parallel Opportunities

- Phase 1: T001 ∥ T002
- Phase 2: T003 ∥ (T005 after T004 can interleave; T005 ∥ T004? No — T005 (models) ∥ T004 (schemas): different files, both parallel; T007 depends on T004; T006 depends on T005)
- Phase 3: T008 ∥ T009 ∥ T010 (three separate test files)
- Phase 4: T016 ∥ T017 (unit ∥ integration)
- Phase 5: T020 single test file
- Phase 6: T022 ∥ T023 (backend ∥ frontend test files)

---

## Parallel Example: User Story 1

```text
# Launch all US1 test-writing tasks together (three files, no overlap):
Task: "Unit tests for adapter — backend/tests/unit/test_openai_client_adapter.py (T008)"
Task: "Unit tests for service — backend/tests/unit/test_ai_assignment_service.py (T009)"
Task: "Integration SC-001 — backend/tests/integration/test_ai_assignment.py (T010)"

# Then sequential implementation (shared files):
T011 adapter → T012 service → T013 ticket_service → T014 router wiring → T015 gates
```

---

## Implementation Strategy

### MVP First (User Story 1 only)

1. Phase 1 (setup) + Phase 2 (foundational)
2. Phase 3 (US1) → **STOP and VALIDATE**: SC-001 journey green with stub
3. This alone delivers the core feature value (auto-assignment with auditable recommendation)

### Incremental Delivery

1. Setup + Foundational → foundation ready
2. US1 → validate → MVP (auto-assignment)
3. US2 → validate → production-safe (resilience)
4. US3 → validate → constitution-complete (override audit)
5. US4 → validate → oversight UX (visibility)
6. Polish gates → ship

### Notes

- Every phase ends green: full pytest + mypy strict (constitution gates)
- The adapter seam (research D9) is the only AI touchpoint — never let `openai` imports leak outside `openai_client_adapter.py`
- Commit after each task or logical group; tests commit before their implementation
