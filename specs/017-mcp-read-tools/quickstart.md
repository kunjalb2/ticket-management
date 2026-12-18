# Quickstart: MCP Ticket Tools Server

**Feature**: 017-mcp-read-tools

Validation guide — proves the four tools end-to-end: identity fail-closed,
scoped reads, leader-only workload, UI-identical creation.

## Prerequisites

- MySQL 8 on localhost:3306 (`root`, no password); backend venv installed
  (`pip install -e .` — picks up the new `fastmcp` dependency)
- Migrations applied: `.venv/Scripts/alembic upgrade head`
- A known user email to bind the server to (any role; use a Super Admin for
  the full walkthrough, e.g. `admin@ticket.local` from
  `scripts/create_initial_admin.py`)
- Optional for Claude Desktop / Claude Code: register the server (stdio):

  ```json
  {
    "mcpServers": {
      "ticket-tools": {
        "command": "C:/Learning/Extra/ticket-new/backend/.venv/Scripts/python.exe",
        "args": ["-m", "mcp_server"],
        "cwd": "C:/Learning/Extra/ticket-new/backend"
      }
    }
  }
  ```

## 1. Configuration (feature-010 discipline)

```bash
cd backend
# personal .env (git-ignored):
echo "MCP_USER_EMAIL=admin@ticket.local" >> .env
```

## 2. Fail-closed check (SC-005)

```bash
cd backend
MCP_USER_EMAIL= .venv/Scripts/python -m mcp_server   # starts, but...
```

Ask the client anything ticket-related ⇒ every tool answers
`status: "unavailable"`; no query hits the database. Same with an unknown or
inactive email.

## 3. Read tools (SC-001/SC-002/SC-004)

With the server bound to a valid identity, in your MCP client:

1. "Show me ticket <known-id>" ⇒ full state + comments + history in one call.
2. Ask about a ticket the identity cannot see (e.g. bind a plain member and
   ask for another team's ticket) ⇒ `not_found` — **identical** to asking for
   id 999999 (no existence leak).
3. "Find critical in-progress tickets" ⇒ scoped list ≤ 20 items, `truncated`
   flag when more exist.
4. Bind a team_member identity and call `team_workload` ⇒ `denied`; bind a
   leader ⇒ per-assignee loads + stale list matching the escalation thresholds.

## 4. Write tool parity (SC-003, FR-012/013)

1. "Create a low-priority ticket for category Bug about X" ⇒ client shows the
   tool call for approval; approve ⇒ `ticket_id` returned.
2. Verify in the app UI (or DB): the ticket exists, its `ticket_history` shows
   the same single `created` row a UI submission writes, and the creator is
   the configured identity — **nothing else** changed.
3. Retry with a nonsense category ("Bugszz") ⇒ structured `invalid_input`,
   and confirm no ticket row was created.
4. Reject the tool call in the client ⇒ nothing is written at all.

## 5. Automated gates

```bash
cd backend
.venv/Scripts/python -m pytest tests/unit/test_mcp_identity.py tests/unit/test_mcp_boundary.py \
  tests/unit/test_escalation_is_stale.py tests/unit/test_config.py \
  tests/integration/test_mcp_get_ticket.py tests/integration/test_mcp_search_tickets.py \
  tests/integration/test_mcp_create_ticket.py tests/integration/test_mcp_team_workload.py \
  tests/integration/test_mcp_tools_readonly.py
.venv/Scripts/python -m mypy app mcp_server
```

Expected: all green, including the create-parity test (audit rows identical to
`POST /api/tickets` for the same payload/actor) and the one-way-import test
(`app` never imports `mcp_server`).

The HTTP app is untouched throughout — no restart needed for the web app, no
frontend regeneration.
