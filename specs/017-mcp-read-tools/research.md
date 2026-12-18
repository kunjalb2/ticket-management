# Research: MCP Ticket Tools Server

**Feature**: 017-mcp-read-tools | **Date**: 2026-12-18

## D1 — MCP library and transport

**Decision**: `fastmcp>=2` (PrefectHQ/FastMCP) over stdio transport.

**Rationale**: FastMCP is the de-facto high-level Python MCP server library: decorating plain async functions registers tools, Pydantic models/documentated type hints become the tool schema automatically, and `mcp.run()` (stdio default) is the entire entrypoint. Stdio is the right transport for a personal dev tool — the AI client spawns and manages the process lifecycle, so there is nothing to deploy, port, or health-check (consistent with the spec's "developer workstation" assumption and Constitution I).

**Alternatives considered**:
- Official low-level `mcp` SDK — manual schema/registration boilerplate; more code for identical behavior; worse learning ROI.
- HTTP (streamable-HTTP) transport — requires a port, process management, and health checks for zero benefit with one local client.
- Hand-rolled JSON-RPC over stdio — reinventing what fastmcp provides; rejected outright.

**Notes**: `fastmcp` is added to `backend/pyproject.toml` runtime deps. Tests never spawn the server — they call the tool functions directly (fastmcp tool functions remain plain awaitables), so the test rig needs no new infrastructure.

## D2 — Identity model (single configured user, fail-closed)

**Decision**: New Settings field `mcp_user_email: str = ""`. At server startup, `identity.py` resolves the email to a `User` row (and requires `is_active`); failure or empty setting marks the server unhealthy and every tool returns a structured `unavailable` error without touching the DB.

**Rationale**: Matches the spec's clarified identity model (one identity per server, learning exercise) and the feature-010 discipline: configuration lives in env files, typed via Pydantic Settings, documented in `backend/.env.example`, with the `tests/unit/test_config.py` parity test extended. Empty default = fail closed — the server can never start with implicit data access.

**Alternatives considered**:
- Per-call `user_email` parameter — lets the conversational client impersonate anyone; rejected (security posture).
- Reusing cookie sessions — meaningless without a browser; rejected.
- CLI arg instead of env — inconsistent with feature 010 (env files are the single config mechanism).

## D3 — Visibility scoping and the indistinguishable not-found rule

**Decision**: Tools call `ticket_service.get_ticket` / `list_tickets` / `apply_scope` verbatim. At the tool layer, the `HTTPException` mapping is: **404 and 403 both map to the same structured `not_found` outcome**; validation errors (422-style) map to structured `invalid_input`.

**Rationale**: `get_ticket` deliberately raises 403 for out-of-scope tickets (app behavior), but the MCP surface must not leak existence to a conversational client (spec FR-002). Collapsing both at the tool boundary satisfies FR-002 without touching the app contract (FR-011). Scoping itself is never reimplemented — `apply_scope` is the single source (FR-010).

## D4 — Lookup payload composition

**Decision**: `get_ticket` tool = `ticket_service.get_ticket` (scoped) + `comment_service.list_comments` + `ticket_service.get_history` + `comment_service.compute_awaiting_response`, serialized into one typed result model.

**Rationale**: Every piece already exists and is scoped by construction (`list_comments` and `get_history` internally re-check visibility via `get_ticket`). `compute_awaiting_response` is the app's computed, never-stored semantics — reuse keeps the answer identical to the UI's.

## D5 — Search parameters and result cap

**Decision**: Wrap `ticket_service.list_tickets(q=…, ticket_status=…, priority=…)`; tool accepts `query`, `status`, `priority` (validated against the enums — invalid values are structured input errors, not silent ignores) and `limit` (default 20, hard clamp at 50; values > 50 are clamped, not rejected). Results sliced before serialization; summary fields only (id, status, priority, assignee name, creator name, created_at, description excerpt).

**Rationale**: `list_tickets` already applies scope-before-filter, the severity-aware order, and ILIKE search — identical semantics to the app list. Cap bounds payload size for a conversational client (spec Assumptions). `assistant_tools.SEARCH_RESULT_LIMIT = 20` sets precedent for the default.

## D6 — team_workload without forking staleness rules

**Decision**: The workload tool composes: `ticket_service.apply_scope` + actionable-status filter (`open`/`in_progress`/`on_hold`, mirroring `escalation_service._ACTIONABLE_STATUSES`) for per-assignee grouping; staleness via a NEW public `escalation_service.is_stale(priority, last_activity_at, now)` that delegates to the existing private helper, with `entered_status_at`/`last_activity_at` derived from history via the existing `entered_status_at_from_history` / `last_activity_at_from_history` helpers. Leader/admin check mirrors `require_role` semantics (`UserRole.team_leader | super_admin`); members get a structured `denied` outcome.

**Rationale**: FR-010 forbids a divergent staleness definition; the only additions to `app/` are a one-line public alias and (inside `mcp_server`, not `app`) no new rule logic. The AI-enrichment half of `list_flags` is deliberately NOT reused — workload is deterministic and must not depend on `OPENAI_API_KEY`.

**Alternatives considered**: Reusing `escalation_service.list_flags` wholesale — drags in AI enrichment, dismissal fingerprinting, and response shapes the tool doesn't want; rejected (Constitution I).

## D7 — Create tool parity with UI creation

**Decision**: Tool accepts `description`, `category` (NAME, not id), `priority`. Server resolves the name case/whitespace-insensitively against active categories (same dedup spirit as skill tags); no match → structured `invalid_input` naming the problem. On success it builds the existing `TicketCreate` schema and calls `ticket_service.create_ticket` verbatim — identical validation, initial status (open vs pending_approval), history row, and commit.

**Rationale**: Conversational clients know category names, not ids (precedent: feature-014's `list_categories` grounding and feature-015 passing category names as data). Routing through `TicketCreate` + `create_ticket` guarantees the SC-003 parity criterion structurally — there is no second creation path to diverge. `HTTPException` (inactive category 409, validation) maps to structured errors; a failed call leaves no partial state (create_ticket commits atomically).

## D8 — mypy and packaging boundary

**Decision**: Add `mcp_server/` to the type gate (`mypy app mcp_server` in the documented command); package ships inside the backend venv (no separate install).

**Rationale**: Constitution II requires strict typing on all application code — a sibling package excluded from mypy would be a suppression by another name. Single venv keeps the learning setup one `pip install -e .` simple. The package is NOT imported by `app/` anywhere — the dependency direction is one-way (`mcp_server → app`), verified by a test that greps for the reverse import.
