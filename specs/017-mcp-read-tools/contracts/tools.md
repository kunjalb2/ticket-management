# Tool Contract: MCP Ticket Tools Server

**Feature**: 017-mcp-read-tools | **Date**: 2026-12-18

This is the external contract of the MCP server — the equivalent of the OpenAPI
schema for the HTTP app. Four tools, stdio transport, one configured identity.

## Server

- Package: `backend/mcp_server/`, launched with `python -m mcp_server` (stdio)
- Identity: resolved once at startup from `MCP_USER_EMAIL` (Settings; empty =
  disabled). Unknown email or inactive user ⇒ server starts but every tool
  returns `status: "unavailable"` and no data access occurs (fail closed).
- Error envelope (all tools): `{"status": "ok" | "not_found" | "invalid_input" |
  "denied" | "unavailable" | "error", "error_detail": str | null, ...}` — tool
  failures are structured results, never protocol-level crashes.

## Tools

### 1. `get_ticket` (read)

| Param | Type | Notes |
|---|---|---|
| `ticket_id` | int | |

Returns `ok` + ticket summary (id, status, priority, description, created_at,
awaiting_response), creator/assignee display names, full comment thread, and
history entries. Out-of-scope AND nonexistent ids return the identical
`{"status": "not_found"}` outcome — no existence leak.

### 2. `search_tickets` (read)

| Param | Type | Notes |
|---|---|---|
| `query` | str \| null | ILIKE on description, or exact ticket id (app semantics) |
| `status` | TicketStatus \| null | invalid value ⇒ `invalid_input` |
| `priority` | TicketPriority \| null | invalid value ⇒ `invalid_input` |
| `limit` | int = 20 | clamped to max 50; never rejected |

Returns `results[]` (id, status, priority, assignee/creator names, created_at,
200-char description excerpt), `total_visible_matches`, `truncated`. Scope
always applied first — results can never exceed the identity's app visibility.
Empty match set is `ok` with `results: []`.

### 3. `team_workload` (read, leader/admin only)

No params. Identity role ∉ {team_leader, super_admin} ⇒ `{"status": "denied"}`.

Returns `per_assignee[]` (display name, open counts per actionable status,
total) over open/in_progress/on_hold tickets in scope, and `stale[]` (id,
priority, status, assignee name, last_activity_at, stale_days) using the
existing escalation thresholds. Deterministic — no AI enrichment, works with
an empty `OPENAI_API_KEY`.

### 4. `create_ticket` (write — the only one)

| Param | Type | Notes |
|---|---|---|
| `description` | str | 1–2000 chars (same bound as UI `TicketCreate`) |
| `category` | str | NAME, resolved case/whitespace-insensitively to an ACTIVE category; unknown ⇒ `invalid_input` naming the problem; inactive ⇒ `invalid_input` |
| `priority` | TicketPriority | |

Returns `ok` + `ticket_id` + `initial_status` (`open`, or `pending_approval`
when the category needs approval).

**Human gate**: execution happens only when the user approves the tool call in
their MCP client; the server keeps no pending state. Execution routes through
`ticket_service.create_ticket` verbatim — validation, initial status, history
row, and audit are identical to a UI submission by the configured identity.
A rejected/failed call writes nothing (atomic transaction).

## Boundary guarantees (contract-level)

1. One-way dependency: `mcp_server → app` only; `app/` never imports
   `mcp_server` (test-enforced).
2. No business rule is restated: visibility, staleness, validation all come
   from existing services (only additions to `app/`: `mcp_user_email` setting,
   public `escalation_service.is_stale` alias).
3. No schema/migration/HTTP-endpoint change; the app's OpenAPI contract is
   untouched (no frontend regeneration needed).
4. Reads are provably side-effect free; the only mutation path is tool #4.
