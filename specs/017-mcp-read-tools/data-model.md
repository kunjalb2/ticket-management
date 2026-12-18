# Data Model: MCP Ticket Tools Server

**Feature**: 017-mcp-read-tools | **Date**: 2026-12-18

## Persisted entities

**None created or modified.** The feature is a pure read/create surface over existing tables
(`tickets`, `ticket_comments`, `ticket_history`, `users`, `teams`, `team_leaders`,
`team_members`, `categories`). No migration ships (FR-011). The only configuration
artifact is the `MCP_USER_EMAIL` environment setting (feature-010 discipline, not a DB entity).

## Reused entities (read/consumed by tools)

| Entity | Used by | Access path (existing, unmodified) |
|---|---|---|
| `User` | identity resolution, scoping, actor on create | `identity.py` lookup by email; `role`/`is_active` gates |
| `Ticket` | all four tools | `ticket_service.get_ticket` / `list_tickets` / `apply_scope` / `create_ticket` |
| `TicketComment` | `get_ticket` | `comment_service.list_comments` |
| `TicketHistory` | `get_ticket`, `team_workload` (staleness) | `ticket_service.get_history`; `escalation_service.entered_status_at_from_history` / `last_activity_at_from_history` |
| `Category` | `create_ticket` (name resolution) | `category_service` active-category lookup |

## Tool I/O shapes (typed Pydantic v2 models in `mcp_server/schemas.py`)

No DB state — these are wire/result models only. Field types reuse `app` enums
(`TicketStatus`, `TicketPriority`, `UserRole`) — never duplicated (Constitution II).

### ToolOutcome (common envelope)

Every tool returns a typed result; errors are structured values, never raised exceptions
crossing the protocol:

- `status`: `Literal["ok", "not_found", "invalid_input", "denied", "unavailable", "error"]`
- `error_detail`: `str | None` — populated for non-`ok` statuses (machine-readable phrasing)

### get_ticket

- Params: `ticket_id: int`
- Result (`ok`): ticket summary (id, status, priority, description, created_at,
  awaiting_response) + `creator`/`assignee` display names + full comment thread
  (author name, content, is_question, created_at) + history entries
  (event_type, actor name, from/to status, timestamp)
- Mapping: app 404 **and** 403 → `not_found` (indistinguishable, FR-002)

### search_tickets

- Params: `query: str | None`, `status: TicketStatus | None`, `priority: TicketPriority | None`,
  `limit: int = 20` (clamped to ≤ 50)
- Result: `results: list[SearchResultItem]` (id, status, priority, assignee/creator names,
  created_at, description excerpt ≤ 200 chars), `total_visible_matches: int`, `truncated: bool`

### team_workload

- Params: none
- Precondition: identity role ∈ {team_leader, super_admin} → else `denied`
- Result: `per_assignee: list[AssigneeLoad]` (user display name, open counts by status,
  total) + `stale: list[StaleTicketItem]` (id, priority, status, assignee name,
  last_activity_at, stale_days) — staleness per existing
  `STALENESS_THRESHOLD_DAYS` (critical 2 / high 5 / medium 10 / low 14)

### create_ticket

- Params: `description: str` (1–2000 — same bound as `TicketCreate`),
  `category: str` (name, resolved case/whitespace-insensitively to an ACTIVE category),
  `priority: TicketPriority`
- Result (`ok`): created `ticket_id`, `initial_status` (open | pending_approval per the
  category's needs-approval flag)
- Execution: existing `TicketCreate` → `ticket_service.create_ticket` verbatim
  (validation, history row, commit identical to UI submission — SC-003 parity)
- Mapping: category inactive → `invalid_input`; category unknown → `invalid_input`
  naming the problem; any app validation error → `invalid_input`; commit failures →
  `error` with no partial state (single atomic transaction inside the service)

## State transitions

None new. `create_ticket` lands tickets in `open` or `pending_approval` exactly as the
UI does; all later transitions remain UI/board-only (no write tool exists for them).

## Validation rules summary

| Rule | Source of truth (reused, not restated) |
|---|---|
| Ticket visibility | `ticket_service.apply_scope` / `_can_see_ticket` |
| Description length 1–2000 | `TicketCreate` schema |
| Priority scale | `TicketPriority` enum |
| Category must exist + be active | `create_ticket` (409 path) |
| Leader/admin-only workload | role check mirroring `require_role` semantics |
| Fail-closed identity | `identity.py` — empty/unknown/inactive `MCP_USER_EMAIL` ⇒ every tool returns `unavailable` |
