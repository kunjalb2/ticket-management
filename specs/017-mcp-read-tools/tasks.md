# Tasks: MCP Ticket Tools Server (Read + Create)

**Input**: Design documents from `/specs/017-mcp-read-tools/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/tools.md, quickstart.md

**Tests**: INCLUDED — Constitution Principle III (Test-First) is non-negotiable in this repo: every phase writes failing tests first, verifies they fail, then implements minimally.

**Organization**: Tasks are grouped by user story so each story can be implemented, tested, and demoed independently. Phases run in spec priority order (US1 P1 → US2 P2 → US4 P2 → US3 P3; US4 precedes US3 within the P2 tie because the workload view is the narrowest audience — spec "Why this priority").

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (US1, US2, US3, US4 from spec.md)
- All backend paths relative to `backend/` (venv: `.venv/Scripts/` on this Windows checkout). **Never run two pytest sessions concurrently** (shared `ticket_management_test` DB).

## Path Conventions

- New package: `backend/mcp_server/` (sibling of `app/`; one-way dependency, never imported by `app/`)
- Tests: `backend/tests/unit/`, `backend/tests/integration/` (existing rig: httpx ASGITransport fixtures; MCP tool tests call tool functions directly with the session fixtures — no stdio, no server spawn)

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Dependency + configuration groundwork; no tool behavior yet

- [X] T001 Add `fastmcp>=2` to the runtime dependency list in backend/pyproject.toml (research D1) and install with `.venv/Scripts/pip install -e .`; verify `python -c "import fastmcp"` works in the venv
- [X] T002 [P] Add `mcp_user_email: str = ""` to `Settings` in backend/app/core/config.py (empty default = fail-closed/disabled, research D2) and document `MCP_USER_EMAIL` in backend/.env.example with a comment that it binds the MCP server to one identity
- [X] T003 [P] Extend the env-parity test in backend/tests/unit/test_config.py to assert the new setting exists, defaults to empty string, and is documented in backend/.env.example (run first — must FAIL before T002)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Package skeleton, typed schemas, fail-closed identity — every tool depends on these

**⚠ CRITICAL**: No user story work can begin until this phase is complete

- [X] T004 [P] Create the package skeleton per plan.md: backend/mcp_server/__init__.py (docstring: one-way dependency boundary), backend/mcp_server/__main__.py (`python -m mcp_server` entry that runs the FastMCP app on stdio via `mcp.run()`), and backend/mcp_server/server.py (FastMCP instance named `ticket-tools` plus a `register_tools()` that future tasks extend — keep thin, no tool bodies yet)
- [X] T005 [P] Define typed tool I/O models in backend/mcp_server/schemas.py per contracts/tools.md: common outcome envelope (`status: Literal["ok", "not_found", "invalid_input", "denied", "unavailable", "error"]`, `error_detail: str | None`) plus result models for all four tools; reuse `TicketStatus`/`TicketPriority` enums imported from app.models.ticket — never restate them (Constitution II)
- [X] T006 Write failing unit tests for identity in backend/tests/unit/test_mcp_identity.py (research D2): empty `MCP_USER_EMAIL` ⇒ unavailable; unknown email ⇒ unavailable; inactive user ⇒ unavailable; known active email resolves to the User — each case asserting NO database query escapes the guard where applicable; verify they FAIL
- [X] T007 Implement backend/mcp_server/identity.py: resolve the configured email to an active `User` once at startup using `app.core.database.get_session_factory()`; expose an `IdentityGuard` whose `require_identity()` returns the User or raises the typed unavailable outcome; make T006 pass
- [X] T008 [P] Add the boundary guard test backend/tests/unit/test_mcp_boundary.py: grep/assert that no module under backend/app imports `mcp_server` (one-way dependency, research D8) — must pass from creation (it guards the empty set now and forever)

**Checkpoint**: `python -m mcp_server` starts on stdio; every future tool can obtain an identity or fail closed; schemas typed.

---

## Phase 3: User Story 1 — Look up a specific ticket in full (Priority: P1) 🎯 MVP

**Goal**: One tool call returns a ticket's complete picture — state, participants, comments, history — for any ticket the configured identity may view, with not-found indistinguishability.

**Independent Test**: Invoke the lookup for a visible ticket ⇒ full payload; for an out-of-scope ticket and a nonexistent id ⇒ identical `not_found` outcomes.

### Tests for User Story 1 (write FIRST, verify FAIL)

- [X] T009 [US1] Integration tests in backend/tests/integration/test_mcp_get_ticket.py: (a) visible ticket returns status, priority, creator/assignee names, comment thread, history entries, and computed `awaiting_response` matching `comment_service.compute_awaiting_response`; (b) member identity asking for another team's ticket gets `status: "not_found"`; (c) nonexistent id gets `status: "not_found"` with an identical envelope to (b) (FR-002 — assert both error payloads are equal); (d) ticket with no comments/history returns empty collections, not errors

### Implementation for User Story 1

- [X] T010 [US1] Implement the `get_ticket` tool in backend/mcp_server/tools.py: compose `ticket_service.get_ticket` + `comment_service.list_comments` + `ticket_service.get_history` + `comment_service.compute_awaiting_response` (research D4); catch `HTTPException` and map **both 404 and 403 to the same `not_found` outcome** (research D3); serialize into the T005 result models
- [X] T011 [US1] Register the `get_ticket` tool in backend/mcp_server/server.py via `register_tools()` with its docstring (the MCP-visible description: what it returns, that out-of-scope ids are indistinguishable from missing ones)

**Checkpoint**: MVP demoable — connect the client per quickstart.md §3 and ask for a ticket.

---

## Phase 4: User Story 2 — Search tickets conversationally (Priority: P2)

**Goal**: Scoped, filtered, capped search over visible tickets with a truncation signal.

**Independent Test**: Seed tickets across statuses/priorities; filtered search returns only matching visible tickets; cap clamps at 50 with `truncated: true`; invalid enum values are structured `invalid_input`.

### Tests for User Story 2 (write FIRST, verify FAIL)

- [X] T012 [US2] Integration tests in backend/tests/integration/test_mcp_search_tickets.py: (a) `status`+`priority` filters return only matching in-scope tickets; (b) free-text `query` matches description ILIKE and exact ticket id (app semantics); (c) results never include tickets outside the identity's scope; (d) `limit` default 20, clamped to 50, `truncated` true only when visible matches exceed the effective cap; (e) no matches ⇒ `ok` with empty list; (f) invalid `status`/`priority` values ⇒ `invalid_input` (never silently ignored — FR/search contract)

### Implementation for User Story 2

- [X] T013 [US2] Implement the `search_tickets` tool in backend/mcp_server/tools.py wrapping `ticket_service.list_tickets(q=…, ticket_status=…, priority=…)` (research D5): validate enum params before the call, clamp `limit` to [1, 50] with default 20, slice results, compute `total_visible_matches`/`truncated` from the scoped query, excerpt descriptions to 200 chars
- [X] T014 [US2] Register `search_tickets` in backend/mcp_server/server.py (docstring: filters, cap, that scoping always applies)

**Checkpoint**: Conversational triage works; US1 + US2 both green.

---

## Phase 5: User Story 4 — Create a ticket from the conversation (Priority: P2)

**Goal**: The single write tool — UI-identical ticket creation gated by the client's tool approval.

**Independent Test**: Create with valid fields ⇒ ticket + exactly the same audit rows a UI submission writes; invalid/unknown category ⇒ structured `invalid_input` and zero rows; rejected approval ⇒ nothing.

### Tests for User Story 4 (write FIRST, verify FAIL)

- [X] T015 [US4] Integration tests in backend/tests/integration/test_mcp_create_ticket.py: (a) **parity test (SC-003)** — create the same ticket twice, once via the tool and once via `ticket_service.create_ticket` with an equal `TicketCreate` as the same user, and assert identical resulting state: initial status (`open` vs `pending_approval` per the category's needs-approval flag), one `created` history row with the same event shape, and no other table deltas; (b) category resolved case/whitespace-insensitively by NAME; (c) unknown category name ⇒ `invalid_input` naming the problem, assert zero new ticket rows; (d) inactive category ⇒ `invalid_input`, zero new rows; (e) description over 2000 chars / empty ⇒ `invalid_input` (same bounds as `TicketCreate`); (f) tool failure leaves no partial state (single atomic transaction)

### Implementation for User Story 4

- [X] T016 [US4] Implement the `create_ticket` tool in backend/mcp_server/tools.py (research D7): resolve the `category` NAME case/whitespace-insensitively against active categories via `category_service`, build the existing `TicketCreate` schema, call `ticket_service.create_ticket(db, data, identity_user)` verbatim — no second creation path; map `HTTPException` (409 inactive category, validation) to `invalid_input`; return created `ticket_id` + `initial_status`
- [X] T017 [US4] Register `create_ticket` in backend/mcp_server/server.py with a docstring that states the human gate: the tool executes only when the user approves the tool call in their client; the server keeps no pending state (FR-013)

**Checkpoint**: Write path proven with audit parity; all read tools still provably side-effect free.

---

## Phase 6: User Story 3 — Leader's team workload overview (Priority: P3)

**Goal**: One call: open tickets grouped per assignee + stale actionable tickets, using the existing escalation staleness rules — leader/admin only.

**Independent Test**: Leader identity gets per-assignee grouping and staleness classifications matching `escalation_service` thresholds; member identity gets `denied`.

### Tests for User Story 3 (write FIRST, verify FAIL)

- [X] T018 [P] [US3] Unit test for the new public alias in backend/tests/unit/test_escalation_is_stale.py: `escalation_service.is_stale(priority, last_activity_at, now)` returns the same verdicts as the existing private helper across all four priorities at their thresholds (critical 2 / high 5 / medium 10 / low 14 days — quote these verbatim in assertions)
- [X] T019 [US3] Integration tests in backend/tests/integration/test_mcp_team_workload.py: (a) leader identity gets per-assignee open-ticket grouping over open/in_progress/on_hold only; (b) a ticket untouched beyond its priority's threshold appears in `stale` with correct `stale_days` (thresholds per STALENESS_THRESHOLD_DAYS); (c) terminal/pending_approval tickets never appear (actionable filter); (d) member identity ⇒ `denied`; (e) empty team ⇒ empty groups, zero counts, `ok`

### Implementation for User Story 3

- [X] T020 [P] [US3] Add a public `is_stale(priority, last_activity_at, now)` function to backend/app/services/escalation_service.py that delegates to the existing private helper (research D6 — the ONLY app/ code change besides config; no rule logic restated)
- [X] T021 [US3] Implement the `team_workload` tool in backend/mcp_server/tools.py: role gate (team_leader/super_admin ⇒ proceed, else `denied` — mirroring `require_role` semantics, never importing the FastAPI dependency), scope via `ticket_service.apply_scope`, actionable-status filter, per-assignee grouping, staleness via `escalation_service.is_stale` + `entered_status_at_from_history`/`last_activity_at_from_history` (deterministic — no AI enrichment, works with empty `OPENAI_API_KEY`)
- [X] T022 [US3] Register `team_workload` in backend/mcp_server/server.py (docstring: leader/admin only, deterministic thresholds)

**Checkpoint**: All four stories independently functional.

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Gates, read-only proof, documentation

- [X] T023 [US4→all] Add the read-only proof test (SC-003) in backend/tests/integration/test_mcp_tools_readonly.py: snapshot row counts across `tickets`, `ticket_comments`, `ticket_history`, `notifications` before/after invoking `get_ticket`, `search_tickets`, and `team_workload` on seeded data — assert zero deltas
- [X] T024 Run the full type gate: `.venv/Scripts/python -m mypy app mcp_server` from backend/ — must be clean, strict (extend any CI/docs command references from `mypy app` to `mypy app mcp_server`)
- [X] T025 Run the full backend suite once, serially: `.venv/Scripts/python -m pytest` — new tests green; confirm no NEW failures beyond the known pre-existing set listed in CLAUDE.md
- [X] T026 [P] Update docs: add a short "MCP server (feature 017)" section to CLAUDE.md (commands: `python -m mcp_server`, `MCP_USER_EMAIL`, the mypy gate change) and run through specs/017-mcp-read-tools/quickstart.md end-to-end (steps 1–5) recording outcomes

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: no dependencies — T002/T003 are a deliberate TDD pair (test first)
- **Foundational (Phase 2)**: depends on Phase 1 (settings exist; fastmcp installed) — BLOCKS all stories
- **US1 (Phase 3)** → **US2 (Phase 4)** → **US4 (Phase 5)** → **US3 (Phase 6)**: priority order; each depends only on Phase 2, so they CAN run in parallel if staffed (but run pytest serially — shared test DB)
- **Polish (Phase 7)**: depends on all stories complete

### User Story Dependencies

- **US1**: foundational only (identity, schemas, skeleton)
- **US2**: foundational only — independent of US1 (shares `tools.py` file, so sequence edits, don't parallel-edit the same file)
- **US4**: foundational only; logically after US2 (file-order only, not a data dependency)
- **US3**: depends on T020 (the `is_stale` alias) which is story-internal; independent of US1/US2/US4

### Within Each Story

- Tests written first, verified FAILING (for the right reason), then minimal implementation, then registration
- tools.py tasks are sequential within the file; the [P] tests/alias tasks touch separate files

### Parallel Opportunities

- T002 ∥ T003 (then flip: T003's test is written first — treat as pair)
- T004 ∥ T005 ∥ T008 (separate files)
- T018 ∥ T019 (different files, both before T020/T021)
- Different stories could be parallelized across sessions ONLY if pytest is never run concurrently (shared `ticket_management_test` DB)

---

## Implementation Strategy

### MVP First (User Story 1 only)

1. Phase 1 → Phase 2 (foundation)
2. Phase 3 (US1) — the full lookup path proves identity → scoping → payload end to end
3. **STOP and VALIDATE**: quickstart.md §3 steps 1–2 against a live client

### Incremental Delivery

- +US2: conversational triage · +US4: the write path with audit parity · +US3: leader overview · Polish closes the gates

### Notes

- Tool bodies stay thin: services in, schemas out, `HTTPException` mapped at the boundary — any business rule you're tempted to add in `mcp_server/` probably belongs in `app/services/` instead
- The only sanctioned edits inside `app/` are T002 (config) and T020 (alias); anything more is scope creep — flag it, don't do it
- Commit after each checkpoint
