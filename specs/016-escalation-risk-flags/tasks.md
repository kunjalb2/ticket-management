# Tasks: Escalation Risk Flags

**Input**: Design documents from `/specs/016-escalation-risk-flags/`

**Prerequisites**: plan.md, spec.md, research.md (decisions D1–D13), data-model.md, contracts/escalation-api.md, quickstart.md

**Tests**: INCLUDED AND MANDATORY — Constitution Principle III (Test-First Development) is non-negotiable: every task's test must be written and verified failing **before** its implementation task. Principle VII additionally requires tests proving the escalation override path is auditable.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

Web app (this repo): `backend/app/` (api, services, schemas, models), `backend/alembic/versions/`, `backend/tests/`, `frontend/src/`. Windows venv prefix for all backend commands: `backend/.venv/Scripts/python -m …`.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Baseline verification — the repo is an established codebase; nothing to initialize.

- [X] T001 Create branch `feature/016-escalation-risk-flags` from `develop` and verify clean-tree baseline: `cd backend && .venv/Scripts/python -m pytest` (expect only the known pre-existing failures listed in CLAUDE.md), `.venv/Scripts/python -m mypy app` (clean), `cd ../frontend && npm run test && npx tsc --noEmit` (clean, excluding the one flaky board test). Record results; no code changes.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Persistence layer + shared typed schemas that US1–US3 all depend on.

**⚠ CRITICAL**: No user story work can begin until this phase is complete.

- [X] T002 [P] Create Alembic migration `backend/alembic/versions/0010_escalation_risk_records.py` (`revision="0010"`, `down_revision="0009"`, naming precedent `0009_triage_suggestion_outcomes.py`): create `escalation_dismissals` (`id` BigInteger PK; `ticket_id` BigInteger FK→tickets.id NOT NULL; `risk_reason` ENUM('staleness','unanswered_question') NOT NULL; `condition_fingerprint` String(64) NOT NULL; `dismissed_by` BigInteger FK→users.id NOT NULL; `created_at` DateTime server_default now; composite index `(ticket_id, risk_reason, condition_fingerprint)` + index on `ticket_id`) and `escalation_decision_records` (`id` BigInteger PK; `ticket_id` BigInteger FK→tickets.id NOT NULL; `risk_reason` ENUM as above NOT NULL; `suggested_priority` existing `ticket_priority_enum` NOT NULL; `rationale` String(500) NULL; `evaluation_layer` ENUM('ai_enriched','rule_based') NOT NULL; `model` String(100) NULL; `final_priority` `ticket_priority_enum` NOT NULL; `acted_by` BigInteger FK→users.id NOT NULL; `created_at` server_default now; indexes on `ticket_id` and `acted_by`); widen `ticket_history.event_type` native ENUM adding `priority_changed` (fits 20-char width; precedent `0007_notification_status_changed_type.py`). Both `upgrade()` and `downgrade()` must work (`downgrade` drops the two tables and restores the ENUM without `priority_changed`).
- [X] T003 [P] Create SQLAlchemy models `backend/app/models/escalation.py`: `EscalationDismissal` and `EscalationDecisionRecord` matching T002's columns exactly (typed `Mapped[...]` columns, `TimestampMixin`-style `created_at` only — no `updated_at`, append-only; no update/delete path ever).
- [X] T004 [P] Add `priority_changed` to `HistoryEventType` in `backend/app/models/ticket_history.py` (keep enum values in lifecycle order, matching the migration's ENUM list order).
- [X] T005 [P] Create Pydantic v2 schemas `backend/app/schemas/escalation.py` per `contracts/escalation-api.md` verbatim: `RiskReason = Literal["staleness","unanswered_question"]`, `EvaluationLayer = Literal["ai_enriched","rule_based"]`, `DegradationReason = Literal["misconfigured","unavailable","timeout","invalid_response"]`, `EscalationFlagOut`, `EvaluationStatus`, `EscalationSummaryOut`, `EscalationFlagsOut`, `EscalationApplyRequest`, `EscalationApplyOut`, `EscalationDismissRequest`, `EscalationDismissOut` (reuse existing `TicketStatus`/`TicketPriority` schema enums; never redefine them).

**Checkpoint**: `alembic upgrade head` + `alembic downgrade -1` + `alembic upgrade head` succeed; models import cleanly; mypy clean.

---

## Phase 3: User Story 1 — Leaders see at-risk tickets with reasons on their dashboard (Priority: P1) — MVP

**Goal**: `GET /api/escalation-flags` returns deterministic, correctly scoped escalation-risk flags (staleness + unanswered creator question) with AI-enriched reason text and a calm rule_based degradation path; the leader dashboard renders the section and a Needs Attention item.

**Independent Test**: Seed tickets meeting known risk conditions (stale relative to priority; unanswered creator question; critical-priority stale; terminal; out-of-scope), sign in as a leader, verify flagged entries appear with reasons/suggestions in scope and out-of-scope tickets never appear; stub the adapter to fail and verify an always-200 `rule_based` response.

### Tests for User Story 1 (write FIRST, verify FAIL)

- [ ] T006 [P] [US1] Write failing unit tests `backend/tests/unit/test_escalation_service.py` covering detection (research D4–D7, D9): staleness thresholds `critical=2, high=5, medium=10, low=14` days (boundary: just-over flags, just-under doesn't); `entered_status_at` derived from latest matching `status_changed` history event else `created_at`; `last_activity_at` = max history `created_at`; only `open`/`in_progress`/`on_hold` evaluated (`pending_approval`/`done`/`rejected` never); primary reason precedence `unanswered_question` > `staleness` (D6); ticket appears once with primary reason; `suggested_priority` = exactly one ladder step up (`low→medium→high→critical`), `None` at `critical`; fingerprint derivation (unanswered question comment id / `entered_status_at` ISO); suppression via `escalation_dismissals` matching `(ticket_id, reason, fingerprint)`; summary counts `active/applied/dismissed` scoped to the viewer; ordering (unanswered first, then smallest remaining margin).
- [ ] T007 [P] [US1] Write failing integration tests `backend/tests/integration/test_escalation_api.py` (GET part): leader sees scoped flags with `reason_text` + `suggested_priority`; Support Leader and Super Admin see all; out-of-scope leader's ticket absent (US1-4); Team Member `GET` → 403 (FR-008); unauthenticated 401; response is HTTP 200 with `evaluation.layer="rule_based"` and `evaluation.reason` ∈ `DegradationReason` when the adapter seam raises `AiTimeout`/`AiUnavailable`/`AiInvalidResponse` and when `openai_api_key` is empty (`misconfigured`) — flags still present with template `reason_text`, null `rationale` (FR-011/FR-012, D3); `evaluation.layer="ai_enriched"` with enriched text when the adapter seam returns drafts; `response_model_exclude_none` behavior (no null `rationale` keys).

### Implementation for User Story 1

- [ ] T008 [P] [US1] Add adapter function `escalation_enrich(candidates: list[EscalationEnrichCandidate]) -> list[EscalationEnrichmentDraft]` + the two Pydantic models to `backend/app/services/openai_client_adapter.py` (D12): one batched `chat.completions.parse`, `temperature=0`, `model=settings.openai_model`, `timeout=settings.openai_timeout_seconds`, candidate payload = ticket-own content only (description, status, priority, entered/last-activity timestamps, question state — FR-014); identical `AiTimeout`/`AiUnavailable`/`AiInvalidResponse` mapping; `parsed`-instance check → `AiInvalidResponse`; this file remains the only `openai` import site.
- [ ] T009 [US1] Implement `list_flags(db, viewer)` in `backend/app/services/escalation_service.py` (D1, D4–D7, D9, D11): `await ticket_service.apply_scope(db, select(Ticket), viewer)` ∩ actionable statuses; one batched `IN` history query grouped in Python (never N+1, `awaiting_response_map` precedent); `comment_service.awaiting_response_map` for the question signal; module constants `STALENESS_THRESHOLD_DAYS` and `AI_ENRICHMENT_CAP = 20`; severity ordering; suppression query on `escalation_dismissals`; call `escalation_enrich` for the capped candidates, merge enriched/template text per candidate; build `EscalationFlagsOut` with summary counts (two counted joins of the record tables against the scoped ticket set). Depends on T005, T008.
- [ ] T010 [US1] Wire degradation: catch `AiError` subclasses around the enrich call in `list_flags` → `layer="rule_based"` + typed `reason` + template text; **no exception may escape** (SC-003, FR-011). Depends on T009.
- [ ] T011 [US1] Create thin router `backend/app/api/escalation.py` (prefix `/api/escalation-flags`, tags `["escalation"]`; `GET ""` handler: `db_dep`, `leader_or_admin = Depends(require_role(UserRole.team_leader, UserRole.super_admin))`, `-> EscalationFlagsOut`, `response_model_exclude_none=True`) and register it in `backend/app/main.py` alongside the existing routers (own prefix — no ordering constraint; triage-before-tickets rule unaffected). Depends on T009.
- [ ] T012 [US1] Verify T006/T007 pass; restart backend, run `npm run generate-api` in `frontend/` and confirm `src/api/schema.d.ts` gained only additions (new paths + component schemas — contract gate, Constitution IV).
- [ ] T013 [P] [US1] Write failing component tests `frontend/src/features/escalation/EscalationRiskSection.test.tsx`: renders flag rows with reason text, ticket link, and suggested priority badge; critical-priority flag shows no suggestion; degraded (`rule_based` + reason) renders a calm in-section note and still lists flags — never an error banner (US1-5); empty flags renders calm "no at-risk tickets"; section hidden/absent for non-leader roles (SC-005).
- [ ] T014 [US1] Implement `frontend/src/features/escalation/hooks.ts` (`useEscalationFlags` TanStack query, distinct query key, enabled only for leader/admin) and `frontend/src/features/escalation/EscalationRiskSection.tsx` per D13 (own query so the dashboard payload is never delayed — SC-001). Depends on T012.
- [ ] T015 [US1] Integrate into `frontend/src/features/dashboard/DashboardPage.tsx`: render `EscalationRiskSection` inside the `super_admin` and `team_leader` sections only, below `NeedsAttention`; add an "At-risk tickets" `AttentionItem` (count = `summary.active`) to the client-assembled Needs Attention lists for those roles (FR-002). Depends on T014.

**Checkpoint**: MVP — a leader sees correctly scoped, degraded-safe flags with reasons and suggestions on the dashboard. US1 fully testable independently.

---

## Phase 4: User Story 2 — One-click escalation with human confirmation and a full audit trail (Priority: P2)

**Goal**: A leader confirms a suggested priority escalation; the priority changes through a new governed `change_priority` path with a `priority_changed` history event (human actor) and an immutable `escalation_decision_records` audit row; cancellation writes nothing.

**Independent Test**: From a flag with a suggestion, confirm → priority changed + history + audit record with recommendation/decision/final value; cancel → nothing anywhere; invalid echo/lost race → typed 409/422, ticket untouched; member/out-of-scope → denied.

### Tests for User Story 2 (write FIRST, verify FAIL)

- [ ] T016 [P] [US2] Write failing integration tests `backend/tests/integration/test_escalation_api.py` (POST escalate part, Principle VII tests): happy path → 200 `EscalationApplyOut`, ticket priority updated, `TicketHistory(priority_changed)` row with the acting leader as `actor_id` and `detail` = `{previous_priority, new_priority, recommendation:{risk_reason, suggested_priority, evaluation_layer, model, rationale}}`, and one `escalation_decision_records` row whose `risk_reason`/`suggested_priority`/`evaluation_layer`/`model`/`final_priority`/`acted_by` match (US2-1, US2-2, FR-006/FR-007); **audit-immutability test** — no update/delete path exists for the record (attempted session mutation of a fetched row must not be supported by any service function); rejected echoes: `suggested_priority` not strictly one ladder step above current → 422 (no downgrade/skip), ticket already at/above suggestion (lost race, two sequential applies) → 409, ticket no longer actionable (`done`) → 409, ticket left `pending_approval` → 409; out-of-scope/nonexistent ticket → indistinguishable 404; Team Member → 403; unauthenticated → 401; and a regression-style test that a 409/422 leaves priority, history, and records byte-untouched (US2-3 cancel semantics at the API boundary).
- [ ] T017 [US2] Implement `change_priority(db, ticket_id, actor, data: EscalationApplyRequest)` in `backend/app/services/ticket_service.py` (D8): `_lock_ticket` FOR UPDATE → per-ticket scope gate (leader/admin per `_can_see_ticket` semantics, D11) → actionable-status check → strict ladder-step validation against the *locked* row → `ticket.priority = suggested` → `_add_history(HistoryEventType.priority_changed, actor, from_status=to_status=current, detail=…)` → insert `EscalationDecisionRecord` with `final_priority` read from the locked row → single commit; conflicts raise typed service errors mapped by the router to 409/422/404. Depends on T005.
- [ ] T018 [US2] Implement `apply_escalation` orchestration in `backend/app/services/escalation_service.py` + `POST /{ticket_id}/escalate` handler in `backend/app/api/escalation.py` (validated echo per D10: server re-validates everything; recommendation recorded exactly as the human confirmed). Depends on T016, T017.

### Implementation for User Story 2 (frontend)

- [ ] T019 [P] [US2] Write failing component tests `frontend/src/features/escalation/EscalationConfirmModal.test.tsx`: modal shows ticket, current → suggested priority, reason, and provenance; confirm sends exactly one apply mutation with the echoed recommendation (FR-005/SC-002 — "exactly one confirmation action"); cancel/Escape/close sends **no** request and leaves all state untouched (US2-3); conflict (409) surfaces a calm inline message, not a crash; highest-priority flags render no escalate control (US2-4).
- [ ] T020 [US2] Implement `frontend/src/features/escalation/EscalationConfirmModal.tsx` (reuses `components/ui/Modal` — Principle IX) and `useApplyEscalation` mutation in `frontend/src/features/escalation/hooks.ts` (invalidates the flags + dashboard + ticket queries on success); wire the escalate button into `frontend/src/features/escalation/EscalationRiskSection.tsx` (hidden when `suggested_priority` is null). Depends on T012, T019.

**Checkpoint**: US1 + US2 both independently functional; Principle VII auditable-override tests green.

---

## Phase 5: User Story 3 — Leaders can dismiss flags that do not warrant action (Priority: P2)

**Goal**: A leader dismisses a flag; it stays hidden while the same condition fingerprint persists, re-appears fresh on a new occurrence, and leaves an immutable who/when/what record.

**Independent Test**: Dismiss → gone on reload while the condition holds; post a new unanswered question (or reset the staleness clock) → fresh flag; duplicate dismissal → 409; record shows who/when/ticket/reason.

### Tests for User Story 3 (write FIRST, verify FAIL)

- [ ] T021 [P] [US3] Write failing integration tests `backend/tests/integration/test_escalation_api.py` (POST dismiss part): happy path → 200 `EscalationDismissOut`, one `escalation_dismissals` row with ticket/reason/server-derived fingerprint/dismissed_by/created_at (US3-3, FR-010); subsequent `GET` omits the flag while the fingerprint persists (US3-1, FR-009); a new unanswered question comment on the same ticket → flag reappears fresh (new fingerprint, US3-2); status change resetting the clock → stale flag can reappear fresh; duplicate dismissal of the same fingerprint → 409 with no second row; ticket row itself unchanged by dismissal (FR-010); Team Member → 403; out-of-scope → 404. Depends on T005 (uses real fingerprints from T009 semantics).
- [ ] T022 [US3] Implement `dismiss_flag(db, viewer, ticket_id, risk_reason)` in `backend/app/services/escalation_service.py` (server-side fingerprint computation per D9/D10 — the client never supplies it; idempotent guard → typed conflict) + `POST /{ticket_id}/dismiss` handler in `backend/app/api/escalation.py`. Depends on T009.

### Implementation for User Story 3 (frontend)

- [ ] T023 [P] [US3] Write failing component tests for the dismiss action in `frontend/src/features/escalation/EscalationRiskSection.test.tsx` (extend): dismiss control opens a lightweight confirm (Modal primitive — Principle IX), confirming sends the dismiss mutation and the row disappears; cancel sends nothing.
- [ ] T024 [US3] Implement `useDismissFlag` mutation in `frontend/src/features/escalation/hooks.ts` (flags-query invalidation on success) and the dismiss control in `frontend/src/features/escalation/EscalationRiskSection.tsx` / `EscalationFlagCard.tsx`. Depends on T022, T023.

**Checkpoint**: US1 + US2 + US3 independently functional; flags stay trustworthy (dismissal + fresh re-evaluation verified).

---

## Phase 6: User Story 4 — Leaders see a summary of escalation activity (Priority: P3)

**Goal**: Compact scoped summary strip (active / applied / dismissed) on the dashboard, fed by the `summary` object already computed in the `GET` payload.

**Independent Test**: Seed active, escalated, and dismissed records in and out of scope; verify the leader's summary counts match in-scope records only (US4-1, US4-2).

### Tests for User Story 4 (write FIRST, verify FAIL)

- [ ] T025 [P] [US4] Write failing component tests for the summary strip in `frontend/src/features/escalation/EscalationRiskSection.test.tsx` (extend): renders `active`/`applied`/`dismissed` from the payload via `formatCount` (zero-raw-float rule), stable accessible labels; counts update after apply/dismiss mutations (invalidation).
- [ ] T026 [US4] Implement the summary strip inside `frontend/src/features/escalation/EscalationRiskSection.tsx` (counts from `summary`, no extra fetch — D13). Depends on T025.
- [ ] T027 [US4] Add integration assertions in `backend/tests/integration/test_escalation_api.py`: with in-scope and out-of-scope flags, decision records, and dismissals seeded, the leader's `summary` matches in-scope records only (US4-2) — extend the GET test rather than adding a new endpoint (contract already covers it).

---

## Phase 7: Polish & Cross-Cutting Concerns

- [ ] T028 Run all quality gates: `backend/.venv/Scripts/python -m pytest` (only known pre-existing failures per CLAUDE.md), `backend/.venv/Scripts/python -m mypy app` clean, `cd frontend && npm run test` green, `npx tsc --noEmit` clean, `alembic upgrade head` + `downgrade -1` round-trip clean.
- [ ] T029 [P] Document feature 016 in `CLAUDE.md` (Architecture section: escalation risk flags paragraph in the established per-feature style) and verify `specs/016-escalation-risk-flags/quickstart.md` steps still match the shipped behavior.
- [ ] T030 Run the full manual walk in `specs/016-escalation-risk-flags/quickstart.md` (seeded scenario steps 1–8) and check off its expected-outcomes checklist.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: none — start immediately.
- **Foundational (Phase 2)**: depends on Setup; **BLOCKS all user stories** (T009's suppression query and summary joins need T002/T003; all handlers need T005).
- **US1 (Phase 3)**: depends on Phase 2. T008 ∥ T006/T007 first (tests fail) → T009 → T010 → T011 → T012 (contract gate) → T013 → T014 → T015.
- **US2 (Phase 4)**: depends on US1's T009/T012 (flag payload shapes the echoed recommendation). T016 (tests fail) → T017 → T018 → T019 → T020.
- **US3 (Phase 5)**: depends on US1's T009 (fingerprint semantics). T021 (tests fail) → T022 → T023 → T024. Independent of US2 — could run in parallel with Phase 4 by a second implementer.
- **US4 (Phase 6)**: depends on US1's GET payload and (for meaningful counts) US2/US3 records; UI tasks T025–T026 only need US1.
- **Polish (Phase 7)**: depends on all desired stories complete.

### User Story Dependencies

- **US1 (P1)**: Foundational only. No cross-story dependencies — the MVP.
- **US2 (P2)**: Consumes US1's flag payload for the echo; otherwise independent (detection changes in US3 don't affect it).
- **US3 (P2)**: Depends on US1's detection/fingerprint logic; independent of US2.
- **US4 (P3)**: Read-only consumer of data produced by US1–US3; backend counts already shipped in US1's GET.

### Within Each Story

Tests are written and verified failing **before** implementation (Constitution III). Models/schemas before services, services before routers (T017 → T018 pattern), backend before frontend `generate-api` (T012 is the contract gate), component tests before components.

### Parallel Opportunities

- **Phase 2**: T002, T003, T004, T005 all touch distinct files — run together.
- **US1**: T006 ∥ T007 ∥ T008 (distinct files); T013 (frontend tests) can be drafted while backend T009–T011 proceed.
- **US2/US3**: T016 ∥ (T017 after T016 fails); T019 ∥ T021 — US2 and US3 are parallelizable across implementers after US1.
- **US4**: T025 ∥ T027.

---

## Implementation Strategy

### MVP First (User Story 1 only)

1. Phase 1 → Phase 2 (foundation).
2. Phase 3 (US1): failing tests T006/T007 → T008–T011 → contract gate T012 → frontend T013–T015.
3. **STOP and VALIDATE**: leader sees scoped flags; degraded provider renders calmly; member dashboard byte-identical (SC-005). Demo-ready.

### Incremental Delivery

1. MVP (US1) → validate → demo.
2. Add US2 (escalation + audit) → validate Principle VII tests → demo.
3. Add US3 (dismissal) → validate fresh-occurrence behavior → demo.
4. Add US4 (summary strip) → validate counts.
5. Phase 7 polish + quickstart walk.

### Parallel Team Strategy

After Phase 2: Developer A takes US1; when US1's backend lands, Developer B takes US2 while Developer C takes US3 (both depend only on US1's detection core); US4 folds into whichever finishes first.

---

## Notes

- Tests are mandatory (Constitution III) — the "optional tests" template note does not apply to this repo.
- Never run pytest sessions concurrently in this checkout (memory: shared test DB).
- Backend restart required before `npm run generate-api` so `/openapi.json` reflects new routes (T012).
- [P] tasks = different files, no dependencies. Commit after each task or logical group. Stop at any checkpoint to validate the story independently.
