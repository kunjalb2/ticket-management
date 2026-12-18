# MCP Ticket Tools Server — Implementation & Operations Guide

Feature 017 (`specs/017-mcp-read-tools/`). This document covers how the
server was implemented, how to connect it to **Claude Code** and **VS Code**,
its **authentication/authorization model**, how to **add a new tool**, and how
to take it from **local testing to a server deployment**.

Condensed validation steps live in `specs/017-mcp-read-tools/quickstart.md`.

---

## 1. What it is

A standalone **stdio MCP server** (`backend/mcp_server/`) that exposes four
typed tools over the existing ticket domain services. It is *not* part of the
FastAPI app — it's a sibling package that shares the app's database, models,
and services, with a **one-way dependency** (`mcp_server → app`; nothing under
`app/` imports `mcp_server`, enforced by `tests/unit/test_mcp_boundary.py`).

```
AI client (Claude Code / VS Code / Claude Desktop)
   │  spawns process, speaks JSON-RPC over stdin/stdout
   ▼
mcp_server (FastMCP, `python -m mcp_server`)
   │  identity guard (MCP_USER_EMAIL, fail-closed)
   ▼
app.services.*  (ticket_service / comment_service / escalation_service /
                 category_service — the SAME code the web UI uses)
   ▼
MySQL (same database as the app — no new tables, no migrations)
```

### The four tools

| Tool | Kind | Params | Notes |
|---|---|---|---|
| `get_ticket` | read | `ticket_id: int` | Full picture: status, priority, creator/assignee names, comment thread, history, computed `awaiting_response`. Out-of-scope and nonexistent ids return the **identical** `not_found` envelope (no existence leak). |
| `search_tickets` | read | `query?`, `status?`, `priority?`, `limit=20` | ILIKE description match or exact ticket id; enum values validated (bad values ⇒ structured `invalid_input`, never silent ignore); cap 20, hard clamp 50, `truncated` flag; visibility scope always applied first. |
| `team_workload` | read | none | **Team Leader / Super Admin only** (others ⇒ `denied`). Per-assignee open counts over open/in_progress/on_hold + stale tickets per the escalation thresholds (critical 2 / high 5 / medium 10 / low 14 days). Deterministic — never calls AI, works with empty `OPENAI_API_KEY`. |
| `create_ticket` | **write** | `description`, `category` (NAME), `priority` | The only mutation. Category resolved case/whitespace-insensitively against active categories; routed **verbatim** through `TicketCreate` + `ticket_service.create_ticket`, so the audit trail is byte-identical to a UI submission. |

Every tool returns one typed Pydantic result whose common envelope is
`status: "ok" | "not_found" | "invalid_input" | "denied" | "unavailable" | "error"`
plus `error_detail`. Failures are structured values, never protocol crashes.

### Key implementation decisions (from research.md D1–D8)

- **D1 — FastMCP over stdio**: the client spawns and manages the process; nothing to deploy, port, or health-check for local use. The only new dependency (`fastmcp>=2`).
- **D2 — one configured identity, fail-closed**: `MCP_USER_EMAIL` (Settings, feature-010 env-file discipline; empty default). Resolved **once** at startup to an active `User` row (`mcp_server/identity.py`). Empty / unknown / inactive ⇒ server still starts, but every tool answers `unavailable` with **zero** database access.
- **D3 — indistinguishable not-found**: the app raises 403 for out-of-scope tickets; the tool layer maps **both 404 and 403 to the same `not_found` outcome** so a conversational client can't probe which ticket ids exist.
- **D4/D5 — compose, don't reimplement**: lookup = `get_ticket` + `list_comments` + `get_history` + `compute_awaiting_response`; search = `list_tickets(q=…, ticket_status=…, priority=…)`. No business rule is restated anywhere.
- **D6 — no staleness fork**: `team_workload` calls the public `escalation_service.is_stale` + `entered_status_at_from_history` / `last_activity_at_from_history` — the exact rules the escalation dashboard uses.
- **D7 — single write path**: `create_ticket` builds the existing `TicketCreate` schema and calls `ticket_service.create_ticket` verbatim. There is no second creation path to diverge (SC-003 parity, verified by test).
- **D8 — packaging & typing**: `mcp_server` ships in the backend venv (`[tool.setuptools] packages`), the mypy gate is `mypy app mcp_server` (strict).

### Module map

```
backend/mcp_server/
├── __init__.py      # one-way dependency boundary docstring
├── __main__.py      # `python -m mcp_server` → register_tools() + mcp.run()
├── server.py        # FastMCP("ticket-tools") + thin @mcp.tool adapters
├── identity.py      # resolve_identity() + IdentityGuard (fail-closed)
├── schemas.py       # typed tool params/results (Pydantic v2)
└── tools.py         # tool bodies: services in, schemas out,
                     # HTTPException → structured outcome
```

`server.py` adapters are 3 lines each: open a session from
`app.core.database.get_session_factory()`, fetch the cached
`IdentityGuard`, call the tested body in `tools.py`. That's why tests never
spawn a server — they call the `tools.py` functions directly with the test
session fixtures.

---

## 2. Connecting a client

Prerequisites (either client):

- Backend venv installed: `cd backend && .venv/Scripts/pip install -e .`
- Migrations applied: `.venv/Scripts/alembic upgrade head`
- An identity email: put `MCP_USER_EMAIL=you@ticket.local` in `backend/.env`
  (personal, git-ignored). Empty/unknown ⇒ server runs fail-closed.
  **Tip:** you can also pass it as an env var in the client config instead —
  a real environment variable beats `.env` (feature-010 precedence), so this
  works even if the process starts in a different working directory.

### Claude Code (CLI)

Project scope (shared via `.mcp.json` at repo root, committed):

```json
{
  "mcpServers": {
    "ticket-tools": {
      "command": "C:/Learning/Extra/ticket-new/backend/.venv/Scripts/python.exe",
      "args": ["-m", "mcp_server"],
      "env": { "MCP_USER_EMAIL": "admin@ticket.local" }
    }
  }
}
```

Or add it from the terminal (creates the same entry):

```bash
claude mcp add ticket-tools \
  -e MCP_USER_EMAIL=admin@ticket.local \
  -- C:/Learning/Extra/ticket-new/backend/.venv/Scripts/python.exe -m mcp_server
```

Then inside a Claude Code session run `/mcp` to see the server, approve it
(project-scoped servers need one approval), and verify the four tools are
listed. Use `--scope local` instead of the default `project` scope if you
don't want the entry committed.

### VS Code (GitHub Copilot agent mode)

VS Code ≥ 1.99 reads MCP servers from `.vscode/mcp.json` (workspace scope):

```json
{
  "servers": {
    "ticket-tools": {
      "type": "stdio",
      "command": "C:/Learning/Extra/ticket-new/backend/.venv/Scripts/python.exe",
      "args": ["-m", "mcp_server"],
      "env": { "MCP_USER_EMAIL": "admin@ticket.local" }
    }
  }
}
```

Then: Command Palette → **"MCP: List Servers"** → *ticket-tools* → Start.
In Copilot Chat, switch to **Agent mode** and open the tools picker (🔧) to
confirm the ticket tools are available.

### Claude Desktop

`claude_desktop_config.json` (Developer settings → Edit Config):

```json
{
  "mcpServers": {
    "ticket-tools": {
      "command": "C:/Learning/Extra/ticket-new/backend/.venv/Scripts/python.exe",
      "args": ["-m", "mcp_server"],
      "env": { "MCP_USER_EMAIL": "admin@ticket.local" }
    }
  }
}
```

### Smoke-test without any client

```bash
cd backend
printf '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"s","version":"0"}}}\n' | \
  MCP_USER_EMAIL= .venv/Scripts/python -m mcp_server
# → {"jsonrpc":"2.0","id":1,"result":{... "serverInfo":{"name":"ticket-tools",...}}}
```

For scripted multi-call walks (initialize → tools/call sequences), use the
helper driver: `.venv/Scripts/python scripts/mcp_walk_client.py calls.jsonl`.

---

## 3. Authentication & Authorization — what's actually enforced

**Your concern ("anyone can create a ticket?") is half right — here's the
precise model:**

### What IS enforced (authorization)

Every tool call executes **as the one configured identity** — there is no
way to pass a user through a tool parameter. All of the app's rules then
apply to that identity, with zero reimplementation:

| Rule | Enforced by |
|---|---|
| Ticket visibility (super admin / Support leader see all; leaders see their teams'; members see created-or-assigned) | `ticket_service.apply_scope` / `_can_see_ticket` |
| Existence-leak prevention (403 and 404 collapse to identical `not_found`) | tool boundary, FR-002 |
| `team_workload` leader/admin-only | role check mirroring `require_role(team_leader, super_admin)` — a member gets `denied` |
| Category must exist and be active | name resolution + `create_ticket`'s 409 path → `invalid_input` |
| Description bounds (1–2000), priority scale | the existing `TicketCreate` schema → `invalid_input` |
| Human gate on the write | the **client's tool-approval prompt** — the model cannot call `create_ticket` without you clicking approve; rejected calls never reach the server, and the server keeps no pending state |

So "anyone can create a ticket" is **wrong** in this sense: creation is only
possible (a) as the single configured identity, (b) after the human approves
the tool call in the client, and (c) with the same validation and audit trail
(`ticket_history.created` row, actor = configured identity) as a UI
submission.

### What is NOT enforced (authentication — the honest caveat)

The **stdio transport itself has no per-request authentication**. The trust
boundary is *your machine*:

- Whoever can run `python -m mcp_server` with an env var **chooses the
  identity** — on a shared machine, anyone with access to your `backend/.env`
  (or able to set `MCP_USER_EMAIL`) can bind the server to any user's email.
  The email is resolved to an active user without a password check, because
  the design assumption (spec: "developer workstation, personal AI client")
  is that the person controlling the process is the person who configured it.
- Tool calls from the connected client are trusted once the process is
  running — MCP stdio has no session tokens.

This is the standard local-MCP trust model (same as Claude Desktop's
filesystem server). It is appropriate for personal use, **not** for a shared
server deployment — see §6 for what to add before going there.

---

## 4. Testing locally

Three layers, run in this order:

### Layer 1 — automated suite (fast, no client)

```bash
cd backend
# All MCP-specific tests (54 tests):
.venv/Scripts/python -m pytest tests/unit/test_mcp_identity.py \
  tests/unit/test_mcp_boundary.py tests/unit/test_escalation_is_stale.py \
  tests/unit/test_config.py tests/integration/test_mcp_get_ticket.py \
  tests/integration/test_mcp_search_tickets.py tests/integration/test_mcp_create_ticket.py \
  tests/integration/test_mcp_team_workload.py tests/integration/test_mcp_tools_readonly.py
# Type gate:
.venv/Scripts/python -m mypy app mcp_server
```

What's proven here: fail-closed identity, the boundary test, threshold
locking, scoping + not-found indistinguishability, search caps and enum
validation, **create parity** (tool vs service produce byte-identical audit
rows), role denial, and the read-only proof (zero row deltas across
`tickets` / `ticket_comments` / `ticket_history` / `notifications`).

**Never run two pytest sessions concurrently** (shared `ticket_management_test` DB).

### Layer 2 — scripted live walk (real stdio, real dev DB)

```bash
cd backend
# fail-closed check:
MCP_USER_EMAIL= .venv/Scripts/python scripts/mcp_walk_client.py <calls.jsonl>
# bound to the identity from .env:
.venv/Scripts/python scripts/mcp_walk_client.py <calls.jsonl>
```

Each input line is a JSON-RPC message (`initialize` →
`notifications/initialized` → `tools/call …`). Walk scenarios:
`get_ticket` on a known id; the same id bound to a member of another team vs
id 999999 (envelopes must be identical); `team_workload` as member (denied)
vs leader; `create_ticket` happy path + nonsense category; verify the DB
afterwards (exactly +1 ticket, +1 `created` history row, no other deltas).

### Layer 3 — real client

Connect Claude Code or VS Code per §2 and ask conversationally:
"Show me ticket 12", "Find critical open tickets", "Create a low ticket for
category *Network & VPN Issues* saying the VPN drops every hour" — approve
the tool call, then confirm in the app UI/DB that the ticket and its single
`created` history row exist.

---

## 5. Adding a new tool

The pattern is strict TDD (constitution Principle III) — each step below was
followed for all four existing tools; copy it.

1. **Contract first** — extend `specs/017-mcp-read-tools/contracts/tools.md`
   with the tool's params, result shape, and error mappings.

2. **Schemas** — add the result model in `mcp_server/schemas.py`, extending
   `ToolOutcome` (so `status` + `error_detail` come free). Import enums from
   `app.models.*` — **never restate them** (Constitution II).

3. **Failing tests** — integration test in `backend/tests/integration/test_mcp_<tool>.py`
   calling the `tools.py` function directly with the `db` fixture and
   `IdentityGuard(user=...)`. Cover at minimum: the happy path, the
   identity's scope boundary, and one structured-error case. Run it —
   it must fail for the right reason (missing function).

4. **Implement** — in `mcp_server/tools.py`:

   ```python
   async def my_tool(db: AsyncSession, guard: IdentityGuard, ...) -> MyToolResult:
       if guard.user is None:
           return MyToolResult(status="unavailable", error_detail=guard.unavailable_reason)
       try:
           ...compose existing app.services calls...
       except HTTPException as exc:
           if exc.status_code in (403, 404):
               return MyToolResult(status="not_found", error_detail=...)  # no existence leak
           raise
       return MyToolResult(status="ok", ...)
   ```

   Rules: services in, schemas out; any business rule you're tempted to add
   probably belongs in `app/services/` instead; batch name lookups via
   `_user_names` (never N+1); map HTTP 403/404 → `not_found` if the data is
   ticket-scoped.

5. **Register** — add the `@mcp.tool` adapter in `server.py::register_tools()`
   with a **docstring that is the tool's contract for the model**: what it
   returns, who may call it, what error statuses mean. The docstring is the
   only prompt engineering surface — make it precise.

6. **Gates** — `.venv/Scripts/python -m mypy app mcp_server` clean; full
   `pytest` green (no new failures beyond the known set in CLAUDE.md); if the
   tool adds a Settings field, extend `.env.example` + the parity test in
   `tests/unit/test_config.py`.

7. **If `app/` must change** — that's a scope event. The feature's sanctioned
   `app/` touches were exactly two (a Settings field, a public alias). New
   business logic belongs in a spec-kit feature flow, not a tool-body PR.

---

## 6. Testing on a server (local → server approach)

**First, a design fact:** the current implementation is deliberately
**stdio** — a personal process spawned *by the client on your machine*
(research D1). "Deploying to the server" therefore has two meaningfully
different paths. Do them in this order.

### Phase A — local client, server database (no new code, do this first)

The MCP server only needs **MySQL reachability**, not to run on the server.
Point it at the server's DB from your machine:

```bash
cd backend
DATABASE_URL="mysql+asyncmy://<user>:<password>@<server-host>:3306/ticket_management" \
MCP_USER_EMAIL=admin@ticket.local \
.venv/Scripts/python scripts/mcp_walk_client.py calls.jsonl
```

Checklist before connecting a real client:

1. **Migrations** on the server DB are current (`alembic upgrade head` — or
   the compose stack already ran them at startup).
2. **Identity user exists and is active** on that DB; decide its role
   deliberately — the server sees exactly what that role sees (bind a plain
   member first to verify scoping, then a leader for `team_workload`).
3. Re-run the **Layer 2 walk** against the server DB (fail-closed check,
   not-found indistinguishability, create parity verified as exactly
   +1 ticket / +1 history row).
4. Network: MySQL must accept your connection (firewall/bind-address); prefer
   an SSH tunnel — `ssh -L 3306:localhost:3306 <server>` — over opening
   3306 to the world.
5. **Write safety**: `create_ticket` now writes to a *shared* database.
   Test the write path on a scratch DB first (or a dedicated staging DB)
   before pointing your daily-driver client at production data.

This phase validates everything except transport-under-server conditions.

### Phase B — MCP server process on the server (HTTP transport)

fastmcp supports non-stdio transports (`fastmcp 4.2.10`: `"http"`,
`"sse"`, `"streamable-http"`). To run remotely:

```python
# __main__.py variant (do NOT commit over the stdio default — add a flag/env):
mcp.run(transport="http", host="127.0.0.1", port=8001)
```

⚠ **Blocker to resolve first — transport authentication.** As written
(§3), the stdio trust boundary is "whoever owns the process." An HTTP
endpoint removes even that: **the current code has no transport
authentication**, so anyone who can reach the port could call the tools *as
the configured identity*. Before exposing HTTP beyond localhost, add:

1. A bearer-token or OAuth auth provider on the FastMCP app (fastmcp ships
   auth support), rejecting requests without the token; **and**
2. Bind to `127.0.0.1` and front it with an SSH tunnel or an authenticating
   reverse proxy — never a raw public port; **and**
3. A decision on identity: HTTP + one configured identity is fine for a
   personal remote DB, but a multi-user HTTP deployment would need
   per-request identity (a real design change — go through the spec-kit
   flow, not an ad-hoc edit).

Server-side runtime options once auth is settled:

- **Plain process**: `systemd` unit or `pm2`-style supervisor running
  `python -m mcp_server` (HTTP variant) with `DATABASE_URL` + the identity
  env from a root-owned env file.
- **Docker**: if the app is deployed via the feature-011 compose stack, add
  an `mcp` service on the *internal* network only (no published port;
  reached via `docker compose exec` or a tunnel), reusing `backend`'s env.

### Server validation checklist (both phases)

| Check | How |
|---|---|
| Migrations current | `alembic upgrade head` idempotent; compose runs it at startup |
| Fail-closed | unset/garbage `MCP_USER_EMAIL` ⇒ every tool `unavailable`, zero queries in the DB log |
| Scoping preserved | member identity cannot see other teams' tickets; envelopes identical to id 999999 |
| Role gates | member ⇒ `team_workload` denied; leader ⇒ grouped output |
| Write parity | tool create ⇒ exactly +1 ticket, +1 `created` history row, actor = identity, no comments/notifications |
| Read-only proof | row counts across the four tables unchanged after a read-only session |
| Gates | the full pytest suite + `mypy app mcp_server` green on the server checkout |

---

## 7. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| Every tool answers `unavailable: MCP_USER_EMAIL is not configured` | Setting empty or env not reaching the process — check client config `env` / `backend/.env`; remember a real env var beats `.env` |
| `unavailable: No user matches MCP_USER_EMAIL` / `inactive` | Email typo, or user deactivated — check `users` table; identity resolution is exact-email, active-only |
| Client shows no tools | Registration happens in `register_tools()` (called by `__main__.main()`); confirm the command is `python -m mcp_server` with the venv's python, not system python |
| `Can't create database / connection refused` | Wrong `DATABASE_URL` for the target DB, or MySQL not reachable — Phase A checklist item 4 |
| Tool result says `invalid_input` | Read `error_detail` — enum values are exact lowercase (`open`, `in_progress`, …), category must match an active category by name |
| mypy failures after edits | Gate is `mypy app mcp_server` (strict) — both packages, not just `app` |
