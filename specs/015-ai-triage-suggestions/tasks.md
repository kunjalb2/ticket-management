# Tasks: AI Triage Suggestions on Ticket Creation

**Input**: Design documents from `/specs/015-ai-triage-suggestions/`

**Prerequisites**: plan.md ✅, spec.md ✅, research.md ✅, data-model.md ✅, contracts/triage-api.md ✅, quickstart.md ✅

**Tests**: Included per story — Constitution Principle III (Test-First Development) is NON-NEGOTIABLE in this repo: write each failing test, verify it fails for the right reason, then implement minimally.

**Organization**: Tasks grouped by user story (US1 P1 → US2 P2 → US3 P2 → US4 P3), following the existing repo layout (`backend/app/{api,services,schemas,models}`, `frontend/src/features/tickets`).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (US1–US4 from spec.md)

## Path Conventions

Web app monorepo: `backend/app/…` + `backend/tests/…`, `frontend/src/…` (Vite venv paths: `backend/.venv/Scripts/` on this Windows checkout).

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Verify the baseline is green before any feature work; no new project scaffolding is needed (everything reuses existing infrastructure).

- [X] T001 Run the baseline gates and record results: `cd backend && .venv/Scripts/python -m pytest` (expect only the known pre-existing failures listed in CLAUDE.md) and `.venv/Scripts/python -m mypy app`; `cd frontend && npm run test && npx tsc --noEmit`. Do not fix pre-existing failures — just confirm the baseline matches CLAUDE.md so new failures are attributable.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Shared AI-call machinery and API schemas that all four user stories depend on.

**⚠ CRITICAL**: No user story work can begin until this phase is complete.

- [X] T002 [P] Write failing unit tests for the new adapter call in `backend/tests/unit/test_openai_client_adapter.py`: stub the OpenAI SDK client and assert `triage_suggest` sends `response_format=TriageSuggestionDraft` with temperature 0, and that `APITimeoutError`→`AiTimeout`, `APIError`→`AiUnavailable`, `ValidationError`→`AiInvalidResponse` (same mapping discipline as `recommend`; follow the file's existing stub pattern, avoiding the mock-construction pitfall of the 3 known-broken tests).
- [X] T003 Create `backend/app/schemas/triage.py` with `TriageSuggestionDraft` (the adapter's structured-output model): `category: str | None`, `priority: str | None`, `summary: str | None` (max_length 300), `rationale: str | None` (max_length 500) — each part independently optional (FR-002).
- [X] T004 Implement `async def triage_suggest(description: str, active_category_names: list[str]) -> TriageSuggestionDraft` in `backend/app/services/openai_client_adapter.py`: `client.chat.completions.parse(model=settings.openai_model, temperature=0, response_format=TriageSuggestionDraft, …)`; active category names passed as data in the prompt (never as instructions over user content, FR-013a discipline); reuse the existing timeout/error mapping verbatim; zero new settings (research D4). Verify T002 tests pass.
- [X] T005 Extend `backend/app/schemas/triage.py` with the shared API models (contracts/triage-api.md): `TriageNoSuggestionReason` (Literal: `misconfigured | unavailable | timeout | invalid_response | no_matching_category | insufficient_input`), `TriageSuggestionRequest` (`description: str` Field(min_length=1, max_length=2000) with a trim-and-reject-blank validator mirroring `TicketCreate.description`), `TriageSuggestionResult` (`status: Literal["suggestion", "no_suggestion"]`; suggestion case: `category: TriageCategoryRef | None` where ref = `{id: int, name: str}`, `priority: TicketPriority | None`, `summary: str | None`, `rationale: str | None`; no-suggestion case: `reason: TriageNoSuggestionReason`), and `TriageSuggestionContext` (`applied: bool` required; `category_id: int | None`, `category_name: str | None`, `priority: TicketPriority | None`, `summary: str | None`, `rationale: str | None`).

**Checkpoint**: Adapter + schemas in place — user story implementation can begin.

---

## Phase 3: User Story 1 — Suggest-only triage pre-fill on the ticket creation form (Priority: P1) 🎯 MVP

**Goal**: Signed-in user requests a suggestion from `/tickets/new`; a strip shows category/optional priority/summary/rationale; Apply pre-fills fields only; Dismiss leaves the form untouched.

**Independent Test**: Open the creation form, enter a description, request a suggestion, verify Apply pre-fills (never submits) and Dismiss changes nothing.

### Tests for User Story 1

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [X] T006 [P] [US1] Write failing unit tests in `backend/tests/unit/test_triage_service.py`: active-category matching (case- and whitespace-insensitive: trim + collapse internal whitespace runs + casefold; matches ACTIVE categories only), insufficient-input gate (description trimmed < 20 chars → `no_suggestion`/`insufficient_input` with NO adapter call — assert the stub was not called), part-dropping (unmatched proposed category dropped, priority outside `TicketPriority` dropped while summary/rationale survive), and all-parts-dropped → `no_suggestion` with the reason from research D7. Stub `openai_client_adapter.triage_suggest` at the module seam (same pattern as AI-assignment tests stub `recommend`).
- [X] T007 [P] [US1] Write failing integration tests in `backend/tests/integration/test_triage_suggestions.py`: `POST /api/tickets/triage-suggestion` happy path returns 200 with `status: "suggestion"` and `category: {id, name}` resolved server-side against active categories (stub the adapter); `401` unauthenticated; blank `description` → `422` (input-shape validation is not an AI failure).

### Implementation for User Story 1

- [X] T008 [US1] Implement `async def suggest_triage(db: AsyncSession, description: str) -> TriageSuggestionResult` in `backend/app/services/triage_service.py` per research D2/D3/D7: insufficient-input gate first (no AI call); fetch ACTIVE category names server-side; call `openai_client_adapter.triage_suggest`; match/validate parts (drop invalid independently); map empty `settings.openai_api_key` → `misconfigured`, `AiTimeout`→`timeout`, `AiUnavailable`→`unavailable`, `AiInvalidResponse`→`invalid_response`; the function NEVER raises (all failures → typed no-suggestion outcome).
- [X] T009 [US1] Create `backend/app/api/triage.py` router — prefix `/api/tickets`, tag `triage` — with `POST /triage-suggestion` as a thin handler (`db_dep` + `current_user` from `app.core.dependencies`, calls `suggest_triage`, always 200); register it in `backend/app/main.py`'s `include_router` sequence.
- [X] T010 [US1] Restart the backend and run `npm run generate-api` in `frontend/` so `src/api/schema.d.ts` reflects the new endpoint (all subsequent frontend tasks type against it).
- [X] T011 [P] [US1] Create the `useTriageSuggestion` mutation hook in `frontend/src/features/tickets/useTriageSuggestion.ts`: typed `api.POST` call, monotonically increasing local request generation where only the latest generation's response may surface (FR-013), explicit `reset` for dismiss/submit-discard.
- [X] T012 [P] [US1] Create `frontend/src/features/tickets/TriageSuggestionStrip.tsx` (dismissible strip: category name, optional priority badge, one-line summary, brief rationale, **Apply** and **Dismiss** buttons, loading and calm no-suggestion states) plus co-located `TriageSuggestionStrip.test.tsx` (Apply invokes onApply with the suggestion; Dismiss invokes onDismiss and renders nothing after; no-suggestion state shows no error styling).
- [X] T013 [US1] Integrate into `frontend/src/features/tickets/NewTicketPage.tsx`: "Suggest fields" button (explicit action only — enabled when the description is non-empty, FR-001), render the strip, Apply maps `category.id` → `categoryId` and `priority` → priority form state (all fields stay editable — FR-005), Dismiss clears strip + pending state, form submit discards any in-flight request (FR-013). Track strip visibility (`shown | dismissed | never`) for US3's context attachment.
- [X] T014 [US1] Run `cd backend && .venv/Scripts/python -m pytest tests/unit/test_triage_service.py tests/integration/test_triage_suggestions.py && .venv/Scripts/python -m mypy app` and `cd frontend && npm run test && npx tsc --noEmit` — all green.

**Checkpoint**: User Story 1 fully functional and independently testable — suggest → apply → submit works with zero server-side writes on suggest/apply (verify manually per quickstart S1/S2/S4).

---

## Phase 4: User Story 2 — Graceful degradation when the AI layer cannot suggest (Priority: P2)

**Goal**: Every AI-side failure (unconfigured, unavailable, timeout, malformed, unmatched category, insufficient input) yields a calm typed no-suggestion outcome — never an error on the creation form.

**Independent Test**: Exercise the suggestion request under each failure condition and verify each returns the typed no-suggestion outcome while ticket creation is unaffected.

### Tests for User Story 2

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [X] T015 [P] [US2] Write failing integration tests in `backend/tests/integration/test_triage_suggestions.py` covering every FR-007 condition, each asserting a **200** response (never 4xx/5xx) with the machine-readable reason: empty `OPENAI_API_KEY` → `misconfigured`; adapter stub raising `AiUnavailable` → `unavailable`; `AiTimeout` → `timeout`; `AiInvalidResponse`/garbage draft → `invalid_response`; proposed category matching no active category → category dropped / `no_matching_category` when nothing usable survives; short description → `insufficient_input` (no adapter call). Each test also creates a ticket afterwards to prove SC-004 (zero added failures).

### Implementation for User Story 2

- [X] T016 [US2] Verify/complete the degradation mappings from T008 against T015 (backend is expected to be mostly green already — fix any gap; do not weaken a test to pass). Run the full new-test files.
- [X] T017 [US2] Ensure the frontend no-suggestion rendering in `frontend/src/features/tickets/TriageSuggestionStrip.tsx` is the calm unobtrusive state (never an error banner; form fully usable; re-request possible) and extend `TriageSuggestionStrip.test.tsx` with a no-suggestion case (FR-007).

**Checkpoint**: User Stories 1 AND 2 both work — the AI layer can never break ticket creation (quickstart S3).

---

## Phase 5: User Story 3 — Auditable suggestions and human overrides (Priority: P2)

**Goal**: Every shown suggestion that leads to a created ticket gets an immutable audit row (original recommendation + applied flag + final values); dismissed/never-shown leaves no trace; recording never blocks creation.

**Independent Test**: Request → apply (or override) → create, then verify the recorded trail shows recommendation, decision, and final values.

### Tests for User Story 3

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [X] T018 [P] [US3] Write failing unit tests in `backend/tests/unit/test_triage_service.py` for outcome classification per research D6 (`applied` + same category → applied; `applied` + different/null suggested category → overridden; `applied=false` → unused) and that `record_outcome` never raises when the insert fails (FR-011).
- [X] T019 [P] [US3] Write failing integration tests in `backend/tests/integration/test_triage_suggestions.py`: create with `triage_suggestion` (`applied: true`, suggested values) → row written with original recommendation + final submitted values read from the ticket; applied-then-changed-category → override recorded with BOTH recommendation and human outcome (Principle VII auditability gate); `applied: false` → unused row; **omitted/null context → no row** (US3-3, FR-006); a simulated outcome-write failure still returns the normal 201 (FR-011 — e.g. monkeypatch the insert to raise and assert the response and ticket row).

### Implementation for User Story 3

- [X] T020 [US3] Create migration `backend/alembic/versions/0009_triage_suggestion_outcomes.py` (`revision="0009"`, `down_revision="0008"`) creating `triage_suggestion_outcomes` exactly per data-model.md: `id` BigInteger PK; `ticket_id` BigInteger FK→`tickets.id` **unique** not null; `applied` Boolean not null; `suggested_category_id` BigInteger FK→`categories.id` nullable; `suggested_category_name` String(80) nullable; `suggested_priority` (existing ticket priority enum) nullable; `suggested_summary` String(300) nullable; `suggested_rationale` String(500) nullable; `model` String(100) nullable; `created_at` DateTime not null server-default. Verify `alembic upgrade head` and `downgrade -1` + re-upgrade run clean.
- [X] T021 [US3] Create `backend/app/models/triage_suggestion_outcome.py`: typed SQLAlchemy 2.0 `TriageSuggestionOutcome` matching the migration (unique `ticket_id`, `lazy="selectin"` relationships `ticket` and optional `suggested_category`), registered in `backend/app/models/__init__.py` alongside the existing models.
- [X] T022 [US3] Add `triage_suggestion: TriageSuggestionContext | None = None` to `TicketCreate` in `backend/app/schemas/ticket.py` (additive, optional — default behavior byte-identical, contracts §2).
- [X] T023 [US3] Implement `async def record_outcome(db: AsyncSession, ticket: Ticket, context: TriageSuggestionContext) -> None` in `backend/app/services/triage_service.py` per research D5: insert the immutable row in its own transaction AFTER ticket creation has committed; snapshot `settings.openai_model` into `model`; final values read from the ticket (never from the client context); any exception → rollback the outcome attempt only, `logger.exception(...)`, return normally (FR-011). No update/delete functions exist (D10).
- [X] T024 [US3] Wire the best-effort call into the `POST /api/tickets` route in `backend/app/api/tickets.py`: after `ticket_service.create_ticket` returns, if `data.triage_suggestion` is present call `triage_service.record_outcome` (its own try/except safety net at the call site is allowed but the service must already never raise).
- [X] T025 [US3] Frontend: in `frontend/src/features/tickets/NewTicketPage.tsx` attach `triage_suggestion` to the `useCreateTicket` payload ONLY when the strip was shown at submit time (`applied` = whether the user clicked Apply); omitted entirely when dismissed or never requested (research D5/D6).
- [X] T026 [US3] Restart backend, `npm run generate-api`, then run `cd backend && .venv/Scripts/python -m pytest tests/unit/test_triage_service.py tests/integration/test_triage_suggestions.py && .venv/Scripts/python -m mypy app` and `cd frontend && npm run test && npx tsc --noEmit` — all green.

**Checkpoint**: User Story 3 works — full audit trail (quickstart S5 SQL verification).

---

## Phase 6: User Story 4 — Leaders see triage suggestion accuracy (Priority: P3)

**Goal**: Team Leaders / Super Admins view role-scoped applied/overridden/unused counts and the most-frequent category override pairs; Team Members get 403.

**Independent Test**: Create tickets with recorded suggestions (some applied, some overridden), verify a leader sees per-scope aggregates and a member cannot.

### Tests for User Story 4

> **NOTE: Write these tests FIRST, ensure they FAIL before implementation**

- [X] T027 [P] [US4] Write failing integration tests in `backend/tests/integration/test_triage_suggestions.py` for `GET /api/tickets/triage-insights`: leader sees `total/applied/overridden/unused` matching seeded outcomes plus `category_overrides` sorted by count desc (US4-1/4-2, SC-005); scope isolation — a regular Team Leader's counts exclude other teams' outcome rows while Support Leader and Super Admin see all (`ticket_service.apply_scope` semantics, research D8); plain Team Member → `403` (FR-010, US4-3).

### Implementation for User Story 4

- [X] T028 [US4] Implement `async def get_insights(db: AsyncSession, viewer: User) -> TriageInsights` in `backend/app/services/triage_service.py`: join `triage_suggestion_outcomes`→`tickets` with `ticket_service.apply_scope(db, stmt, viewer)` as the visibility base (dashboard_service.py:241 precedent), classify per D6, aggregate override pairs `{from_category_id, from_category_name (snapshot), to_category_id, to_category_name (live), count}` sorted desc.
- [X] T029 [US4] Add `GET /triage-insights` to `backend/app/api/triage.py` — thin handler gated by `require_role(Role.team_leader, Role.super_admin)` from `app.core.dependencies` (never inline role checks); add the `TriageInsights` response schema to `backend/app/schemas/triage.py`.
- [X] T030 [US4] Restart backend, `npm run generate-api`, and verify `npx tsc --noEmit`.
- [X] T031 [US4] Create the routed insights view `frontend/src/features/triage/TriageInsightsPage.tsx`: count tiles (applied/overridden/unused) + category-override breakdown table (use `components/ui/` primitives and `lib/format.ts` helpers); register the route in `frontend/src/routes.tsx` behind a leader/admin `RequireRole` guard with a nav entry visible only to leaders (Principle VIII: URL-routed, refresh-safe) and add a co-located component test covering routed identity + leader-only rendering.

**Checkpoint**: All four user stories independently functional.

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Cross-story validation and documentation.

- [X] T032 [P] Update `CLAUDE.md` architecture section with a feature-015 paragraph (suggest-only flow, `triage_suggestion_outcomes` immutability, insights endpoint, zero new AI settings) following the existing per-feature format.
- [X] T033 Run the full quality gate: `cd backend && .venv/Scripts/python -m pytest && .venv/Scripts/python -m mypy app` (only known pre-existing failures allowed) and `cd frontend && npm run test && npm run build`; then run `alembic upgrade head` against the dev DB and walk `specs/015-ai-triage-suggestions/quickstart.md` scenarios S1–S6 end-to-end.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: none — start immediately
- **Foundational (Phase 2)**: depends on Setup; **BLOCKS all user stories** (adapter + shared schemas)
- **US1 (Phase 3)**: depends on Foundational — the MVP increment
- **US2 (Phase 4)**: depends on US1 (same endpoint/service files; independently *testable* via adapter stubs)
- **US3 (Phase 5)**: depends on US1 (frontend strip-visibility state) and Foundational schemas; independent of US2
- **US4 (Phase 6)**: depends on US3 (consumes the outcome rows; no data without them)
- **Polish (Phase 7)**: depends on all stories complete

### User Story Dependencies

- **US1**: Foundational only. No dependency on other stories.
- **US2**: Extends US1's endpoint/service — implemented after US1 but each degradation condition is verified independently via stubs.
- **US3**: Needs US1's strip visibility tracking; backend recording is otherwise self-contained (migration → model → schema → service → route wiring, strictly in that order).
- **US4**: Read-only over US3's table; `apply_scope` reuse means no new visibility logic.

### Within Each Story

Tests (fail first) → service → endpoint → schema regeneration → frontend hook/component → page integration → gates. Models/migrations strictly before services that use them (US3).

### Parallel Opportunities

- T002 (adapter tests) ∥ T003/T005 (schemas, same file so sequential with each other but parallel with T002)
- T006 ∥ T007 (US1 unit ∥ integration tests, different files)
- T011 ∥ T012 (hook ∥ strip component, different files) — both after T010
- T018 ∥ T019 (US3 unit ∥ integration tests)
- T032 ∥ T033's first half (docs while gates run is not possible in one tree — treat T032 as parallel-safe with nothing else)
- US3 backend (T020–T024) and US4 test-writing (T027) could overlap in a multi-dev setting, but T028 depends on T020/T021 existing

---

## Implementation Strategy

### MVP First (User Story 1 only)

1. Phase 1 baseline check → Phase 2 foundational
2. Phase 3 (US1) → **STOP and VALIDATE**: quickstart S1/S2/S4 manually + new tests green
3. Demo-ready: suggest-only pre-fill works; no audit table needed yet

### Incremental Delivery

1. Foundational → US1 (MVP!) → validate → US2 (hardening; feature becomes shippable)
2. US3 (audit — constitutional requirement for AI features, Principle VII) → validate via S5
3. US4 (leader insights) → validate → Phase 7 polish

### Notes

- [P] tasks = different files, no dependencies
- Every AI-adjacent change keeps the FR-007 invariant: failures are typed outcomes, never exceptions escaping the service
- Commit after each task or logical group; stop at any story checkpoint to validate independently
