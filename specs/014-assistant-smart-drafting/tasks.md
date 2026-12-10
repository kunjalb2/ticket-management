# Tasks: Assistant Smart Drafting & UI Polish

**Input**: Design documents from `/specs/014-assistant-smart-drafting/`

**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/assistant-tools.md, quickstart.md

**Tests**: Included — the constitution (Principle III, Test-First Development) mandates failing tests before implementation for every behavior. Backend changes use the existing `_chat` adapter seam and scripted adapters so no live model is needed.

**Organization**: Tasks grouped by user story (US1 One-prompt ticket drafting, US2 Smart inference across all tools, US3 Assistant page UI).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

Web app (per plan.md): `backend/app/`, `backend/tests/`, `frontend/src/`

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Verify the feature-013 baseline before touching anything

- [X] T001 Run the existing assistant test files (`backend/tests/unit/test_assistant_tools.py`, `tests/unit/test_assistant_service.py`, `tests/integration/test_assistant_api.py`, `tests/integration/test_assistant_mutations.py`, `tests/integration/test_assistant_permission_parity.py`), backend `mypy app`, and frontend `npm run test` + `npx tsc --noEmit` on the clean tree; record results so regressions in later phases are attributable (expect only the CLAUDE.md-documented pre-existing failures)

**Checkpoint**: Baseline recorded — no foundational work needed (the turn pipeline, pending-action store, and confirmation mechanics are reused unchanged; data-model.md documents zero schema changes).

---

## Phase 2: Foundational (Blocking Prerequisites)

**None.** This feature adds no models, migrations, endpoints, or shared infrastructure (plan.md Constitution Check: all gates pass on reuse). User stories start directly after Phase 1.

---

## Phase 3: User Story 1 — One-Prompt Ticket Drafting (Priority: P1) — MVP

**Goal**: A single ticket request (e.g., "raise a new ticket as I am unable to login to client crm even if connected to VPN") produces a complete, ready-to-confirm draft in the same turn — category grounded against real active categories, priority inferred (work-blocking → critical) — with no clarifying question.

**Independent Test**: Send the filed-bug prompt with the scripted adapter; assert the response contains a pending ticket draft with critical priority and the matched active category, and the assistant reply asks no category/priority question. Per spec.md Acceptance Scenarios 1–4.

### Tests for User Story 1 (write FIRST, verify they FAIL)

- [X] T002 [P] [US1] Regression test for the filed bug in `backend/tests/integration/test_assistant_api.py`: scripted adapter scenario — POST "raise a new ticket as I am unable to login to client crm even if connected to VPN" as a signed-in member with a plausible active category seeded; assert the turn returns a `create_ticket` pending action with `priority == "critical"` and a `category_id` belonging to a seeded active category, and the assistant message content contains NO question about category or priority (no "?" requesting those fields); assert zero tickets were created yet (confirmation gate intact)
- [X] T003 [P] [US1] Unit tests in `backend/tests/unit/test_assistant_tools.py`: a `list_categories` tool exists in `TOOL_DEFINITIONS` and its handler returns ONLY active categories (seed one inactive + two active via the test DB; assert the inactive one is absent, IDs/names present); assert `propose_ticket` still creates a pending action and never writes a ticket (unchanged guarantee)

### Implementation for User Story 1

- [X] T004 [US1] Add the `list_categories` read tool to `TOOL_DEFINITIONS` and implement its handler in `backend/app/services/assistant_tools.py`: no parameters, delegates to `category_service.list_categories(db)` (default `include_inactive=False` — active only), returns `{"categories": [{"id": ..., "name": ...}]}`; register in `execute_tool` dispatch (contracts/assistant-tools.md)
- [X] T005 [US1] Rewrite the smart-drafting instructions: in `backend/app/services/assistant_tools.py` change `propose_ticket`'s description from "ask the user first" to derive-it-yourself guidance (call `list_categories` when category context is needed, match closest active category, never ask for category/priority, ask only when NO plausible category exists); in `backend/app/services/assistant_service.py` extend `_SYSTEM_PROMPT` with the priority-inference rules (explicit user priority verbatim; blocked-from-work/locked-out-of-production-or-client-system → critical; degraded/deadline → high; routine → low/medium) and the compose-the-description guidance (concise problem statement + user's own words, per research D6)
- [X] T006 [US1] Verify: `pytest tests/unit/test_assistant_tools.py tests/integration/test_assistant_api.py` green (T002/T003 pass), full `python -m mypy app` clean; then run existing assistant suites to confirm the confirmation gate, void-on-unrelated-message, and permission-parity behaviors are unchanged

**Checkpoint**: The filed bug is fixed end-to-end — one prompt yields a confirmable critical-priority draft. MVP demonstrable (quickstart.md Scenario 1–3).

---

## Phase 4: User Story 2 — Smart Inference Across All Tools (Priority: P1)

**Goal**: The same derive-don't-ask behavior applies to comment drafting (target ticket inferred from context), vague references ("that ticket", "the other one") resolve from conversation context, ambiguity produces exactly ONE disambiguating question, and an explicit one-click Cancel voids the draft deterministically without a model call.

**Independent Test**: With the scripted adapter, draft a comment after discussing a ticket → pending action targets that ticket with no "which ticket?" question; send "cancel" → pending action voided, honest reply stored, model adapter invoked zero times.

> **Depends on US1**: US2 edits the same files (`assistant_service.py`, `assistant_tools.py`) — implement sequentially after Phase 3 to avoid same-file conflicts.

### Tests for User Story 2 (write FIRST, verify they FAIL)

- [X] T007 [P] [US2] Unit tests in `backend/tests/unit/test_assistant_service.py`: deterministic cancellation — with a pending action present, `send_message(db, user, "cancel")` voids the pending action, stores an assistant message saying the draft was dropped, and the `_chat` seam is NEVER invoked (patch/assert on `assistant_service._chat`); "confirm" still executes (existing behavior regression); an unrelated message still voids pending AND invokes the model (existing behavior regression); membership edge — "cancel that idea, actually proceed" is NOT in `CANCELLATION_REPLIES` (exact-match, fail-safe per contracts/assistant-tools.md)
- [X] T008 [P] [US2] Integration tests in `backend/tests/integration/test_assistant_api.py`: (a) cancel turn — POST "cancel" with a pending draft present returns `pending_action: null` and a dropped-draft assistant message, completed without a model call (scripted adapter asserts zero invocations); (b) comment-from-context — scripted adapter scenario where the user first asks about ticket 42 then says "post a comment saying I restarted the VPN and it still fails"; assert the resulting `add_comment` pending action targets ticket 42 with the exact body and the reply asks no target-ticket question

### Implementation for User Story 2

- [X] T009 [US2] Add `CANCELLATION_REPLIES` frozenset ({"cancel", "no", "don't", "discard", "never mind", "forget it"}) and a `_is_cancellation` helper with the same normalization as `_is_affirmative` in `backend/app/services/assistant_service.py`; add the deterministic branch in `send_message` (checked alongside `confirming`): void the pending action, store an honest "draft dropped" assistant reply, do NOT invoke `_run_turn` — cancellation check happens before the model path, never executes a write (FR-011 intact)
- [X] T010 [US2] Rewrite the cross-tool inference instructions: in `backend/app/services/assistant_tools.py` change `propose_comment`'s description to resolve-the-target-yourself guidance (infer ticket from request or conversation context; unique visible candidate → proceed; genuinely ambiguous → ONE question listing candidates; infer `is_question` from phrasing); in `backend/app/services/assistant_service.py` extend `_SYSTEM_PROMPT` with context-resolution rules (resolve "that ticket"/"the other one"/"it" from the reasoning window; one disambiguating question max; multiple ticket requests → draft the first, queue the rest sequentially per research D5)
- [X] T011 [US2] Verify: `pytest tests/unit/test_assistant_service.py tests/integration/test_assistant_api.py` green, `python -m pytest tests/unit tests/integration` shows only documented pre-existing failures, `python -m mypy app` clean

**Checkpoint**: Smart inference works across draft tools with deterministic cancel; confirmation-gate guarantees byte-identical (quickstart.md Scenarios 4–5).

---

## Phase 5: User Story 3 — Modernized Assistant Page UI (Priority: P2)

**Goal**: The assistant page presents a polished chat experience — distinct bubbles with timestamps, auto-scroll, working indicator, example-prompt empty state, and a full-field confirmation card with one-click Confirm/Cancel — using the existing design system.

**Independent Test**: Vitest component tests + visual inspection of `/assistant`: card renders every draft field with working buttons; empty state chips send prompts; timestamps render; working indicator shows during send.

> **Independent of US1/US2 backend work** (frontend-only; uses the unchanged API contract). Can proceed in parallel with Phases 3–4 by a second contributor.

### Tests for User Story 3 (write FIRST, verify they FAIL)

- [X] T012 [P] [US3] Create `frontend/src/features/assistant/PendingActionCard.test.tsx`: ticket draft renders description, category name (resolved from the categories query), and a priority badge; comment draft renders ticket number, body, and question flag; clicking Confirm invokes the send mutation with exactly `"confirm"`; clicking Cancel invokes it with exactly `"cancel"`; when the category name is unavailable the card falls back to `Category #<id>` (research D8)
- [X] T013 [P] [US3] Extend `frontend/src/features/assistant/AssistantPage.test.tsx`: empty conversation renders an example-prompt state with clickable chips that send the chip's text through the send mutation; messages render timestamps; a working indicator with `aria-live="polite"` renders while the send mutation is pending; the list auto-scrolls to the newest message (assert scroll behavior on message append)

### Implementation for User Story 3

- [X] T014 [US3] Rewrite `frontend/src/features/assistant/PendingActionCard.tsx`: prominent card (design-system `Card` conventions) listing every draft field — tickets: description, category name + `Badge` for priority; comments: ticket #, body, question flag; add design-system `Button` Confirm/Cancel actions wired to the existing `useSendAssistantMessage` mutation with `"confirm"` / `"cancel"` (server-identical to typing, per contracts/assistant-tools.md); category name via the existing categories query hook from `features/categories` (add a minimal typed hook reusing the generated `schema.d.ts` types only if none exists — never hand-write contract types)
- [X] T015 [US3] Uplift `frontend/src/features/assistant/MessageList.tsx`: add timestamps to each bubble using `lib/format.ts` helpers (no raw dates), refine bubble styling for user/assistant distinction, add auto-scroll-to-bottom on message count change (ref + effect, respecting user scroll-up), and replace the empty-state text with an example-prompt state (3–4 chips: status check, find my open tickets, raise a ticket, my notifications)
- [X] T016 [US3] Uplift `frontend/src/features/assistant/AssistantPage.tsx`: polished header (title + New conversation button), animated working indicator with `aria-live="polite"` (complete-at-once answers unchanged — no streaming, per feature-013 clarification), comfortable spacing consistent with the app's Tailwind conventions; no route change (`/assistant` stays, Principle VIII refresh-safety preserved by server-stored thread)
- [X] T017 [US3] Verify: `npm run test` green including the new/updated assistant tests, `npx tsc --noEmit` clean

**Checkpoint**: All user stories independently functional (quickstart.md Scenario 6).

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Contract verification, full-suite gates, and documentation

- [X] T018 Verify the OpenAPI contract is unchanged: restart the backend, fetch `/openapi.json`, and diff the assistant paths/schemas against the pre-feature schema (expect zero diff → `npm run generate-api` NOT needed, gate 4 of the constitution satisfied); document the check result in the task notes
- [X] T019 Run the full quality gates: `backend`: `python -m pytest` (only CLAUDE.md-documented pre-existing failures allowed) + `python -m mypy app`; `frontend`: `npm run test` + `npx tsc --noEmit` + `npm run build`
- [X] T020 Run `specs/014-assistant-smart-drafting/quickstart.md` end-to-end with the backend up and seeded categories (Scenarios 1–6) against the real model; record outcomes honestly (any scenario failing with the live model is a defect to fix, not a note)
- [X] T021 Update `CLAUDE.md` Ticket Assistant section with the feature-014 behavior (one-turn smart drafting, `list_categories` tool, deterministic cancellation set, upgraded assistant page) so the project guide stays accurate

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: T001 first — baseline attribution
- **Foundational (Phase 2)**: none exists
- **US1 (Phase 3)**: after T001; T002/T003 (tests) before T004/T005 (implementation); T006 last
- **US2 (Phase 4)**: after US1 (same files — sequential); T007/T008 before T009/T010; T011 last
- **US3 (Phase 5)**: independent of US1/US2 (frontend-only, unchanged contract); T012/T013 before T014–T016; T017 last
- **Polish (Phase 6)**: after all stories complete

### User Story Dependencies

- **US1 → US2**: sequential (shared backend files); US2 without US1 would leave the filed bug unfixed in the primary flow
- **US3**: fully parallel with US1/US2 (different files, no contract coupling)

### Parallel Opportunities

- T002 + T003 (different test files)
- T007 + T008 (different test files)
- T012 + T013 (different test files)
- T014/T015/T016 touch different frontend files but share styling conventions — sequential within one contributor is fine; T012/T013 can run while backend stories proceed
- A second contributor can take US3 (frontend) while another takes US1→US2 (backend)

---

## Implementation Strategy

### MVP First (US1 only)

1. T001 baseline → Phase 3 (T002–T006)
2. **STOP and VALIDATE**: the filed-bug regression test passes; quickstart Scenario 1 demonstrates the fix end-to-end
3. This alone resolves the reported issue — ship-safe increment

### Incremental Delivery

1. US1 (MVP) → validate
2. US2 (deterministic cancel + cross-tool inference) → validate
3. US3 (UI uplift) → validate independently
4. Phase 6 polish: contract check, full gates, live-model quickstart, docs

### Notes

- All prompt/constant changes are in-code product rules — zero new settings (feature-013 directive)
- Every write still requires explicit confirmation: inference changes only how drafts are *produced*, never whether they *execute* (FR-011, Constitution VII)
- Verify tests fail for the right reason before implementing (constitution Principle III)
- Commit after each task or logical group
