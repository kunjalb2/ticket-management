# Research: Ticket Assistant (feature 013)

**Date**: 2026-12-10 | **Spec**: [spec.md](./spec.md) | **Plan**: [plan.md](./plan.md)

All NEEDS CLARIFICATION items from the Technical Context are resolved below. No
open questions remain after the two clarify sessions (2026-12-10).

## D1 — Tool-calling architecture: "MCP Tool calling" (user directive)

**Decision**: Implement the agent loop as an OpenAI SDK tool-calling loop whose
tool registry follows the MCP tool-calling convention — every tool is a named
entry with a JSON-Schema input description, a typed output, and server-side
execution as the signed-in user. Tools live in `assistant_tools.py` as a typed
registry (`TOOL_DEFINITIONS` for the wire format + `execute_tool(name, args,
context)` for dispatch). No external MCP server, no MCP client library.

**Rationale**: The user directive asks for MCP-style tool calling; the project
already ships the OpenAI SDK (feature 004) and the constitution forbids
unjustified new dependencies (Principle I). The MCP convention (declarative
tool schemas, server-executed tools, structured results) is honored exactly;
adding a real MCP client/server pair would add moving parts with no
capability gain for a single-process web app.

**Alternatives considered**:
- External MCP server process (real MCP protocol over stdio/HTTP): rejected —
  second process, transport layer, and deployment surface for zero benefit
  (Principle I, V no-in-process-state is not violated by in-process tools).
- Single mega-prompt with no tools: rejected — the model would guess ticket
  data and invent facts, violating FR-010 grounding.

## D2 — The model never executes writes (FR-013a, FR-014, Principle VII)

**Decision**: The tool registry contains **read tools** (grounding) and
**draft tools** (propose_ticket / propose_comment) only. Draft tools create a
`pending_action` row; they never touch tickets or comments. Execution of a
pending action is a **deterministic service-layer step**: when the user's
immediate next message confirms (affirmative match), `assistant_service`
executes it by calling `ticket_service.create_ticket` /
`comment_service.post_comment` — the same audited paths as the UI. The model
is never given an execute/write tool, so injected instructions in ticket
content (FR-013a) cannot cause writes regardless of prompt quality.

**Rationale**: Prompt-injection defense must not rely on the model resisting;
making writes structurally impossible for the model is testable and aligns
with Principle VII (AI output advisory until human confirms).

**Alternatives considered**:
- Model-executed writes gated by system-prompt rules only: rejected —
  unverifiable, injection-fragile.
- Frontend-mediated confirmation (click a button outside the thread):
  rejected by clarify session (in-chat lightweight confirmation chosen).

## D3 — Confirmation state machine (clarify Q: pending-action lifecycle)

**Decision**: `assistant_pending_actions` rows carry `status`:
`pending → confirmed | voided`. Voiding rules (FR-015):
- User's next message modifies the content → draft updated, new summary,
  still pending (supersede = update payload, reset created_at).
- User's next message cancels → status `voided`.
- User's next message is unrelated (not affirmative/negative/modifying) →
  status `voided`.
- Affirmative next message (match against a small deterministic set: yes /
  confirm / proceed / go ahead / looks good / create it / post it) AND the
  pending action is the immediately preceding assistant turn's proposal →
  status `confirmed`, execute, then delete/keep row per D6.
Only one pending action per user at a time; a new draft supersedes an older
one (old row voided).

**Rationale**: Immediate-reply binding was clarified 2026-12-10 (Q: stale
"yes" → voided). The affirmative set is deliberately small and English-only;
anything ambiguous is treated as unrelated → void (fail-safe).

## D4 — Conversation storage model (clarify Q1/Q5)

**Decision**: `assistant_messages(id, user_id FK, role ENUM('user','assistant'),
content TEXT, created_at)` — one ongoing thread per user selected by
`user_id` ordering by `created_at, id`. "New conversation" = `DELETE FROM
assistant_messages WHERE user_id = :uid` (hard delete, FR-009) in the same
transaction that voids/deletes pending actions. No conversation table needed
— the thread *is* the user's rows.

**Rationale**: Simplest shape satisfying persistence (FR-008), privacy
(FR-009a), and hard delete (clarify Q5). A separate conversations table
would be a redundant aggregate for a single-thread-per-user model.

## D5 — Reasoning window & turn budget (clarify Q3/Q4; FR-023/FR-024)

**Decision**: Module-level constants in `assistant_service.py` (NOT settings —
user directive: zero new configuration):
- `REASONING_WINDOW_MESSAGES = 40` — last 40 messages sent to the model
  (older remain visible in the UI, FR-024).
- `TURN_BUDGET_SECONDS = 30` — `asyncio.timeout(30)` wraps the whole loop;
  on expiry an honest assistant failure message is persisted and returned.
- The per-call model timeout stays `openai_timeout_seconds` (10 s, reused).
- `RATE_LIMIT_WINDOW_SECONDS = 60`, `RATE_LIMIT_MAX_MESSAGES = 10` —
  enforced by counting stored user-role messages in the window (no extra
  state; D4 storage doubles as the counter) → HTTP 429 (FR-022).

**Rationale**: Constants are product rules, not environment-specific config;
env-driven settings are reserved for deployment values (feature 010 rules).
Counting from `assistant_messages` avoids a duplicate rate-limit table.

## D6 — Pending action rows after execution

**Decision**: On execution (confirmed), the row is deleted in the same
transaction as the write; the assistant's success message quotes the
outcome (ticket number / comment posted). On void, the row is deleted too —
`assistant_pending_actions` only ever holds at most one live row per user.

**Rationale**: Keeps the table a pure "currently awaiting confirmation"
store; no status archaeology needed. Audit integrity lives in
`ticket_history`/comments, not here.

## D7 — Degradation & unavailability (FR-019, clarify session 1)

**Decision**: Empty `openai_api_key` → `POST /api/assistant/messages` returns
503 with a typed error body; the frontend shows an "assistant unavailable"
state; `GET /api/assistant/messages` still serves stored history. All other
endpoints of the app are untouched. Model/API failures mid-turn persist an
honest assistant failure message (never a fabricated answer, FR-010/FR-018).

**Rationale**: Mirrors feature 004's disabled-key behavior (`ai_fallback`,
reason "disabled") without inventing a second configuration axis.

## D8 — Extension of `openai_client_adapter`

**Decision**: Add one function `assistant_chat(messages, tools) -> ToolCallResult`
to the existing adapter (the only `openai` import site, research D9 of 004).
It wraps `client.chat.completions.create` with `tools=...` (not structured
`response_format`), reuses `settings.openai_model` and
`settings.openai_timeout_seconds`, and maps `APITimeoutError`/`APIError` to
the existing typed `AiTimeout`/`AiUnavailable` errors. Tests stub at this
seam exactly as 004 does — no live API calls in tests.

**Rationale**: Keeps the single-import-site rule intact; the agent loop in
`assistant_service` stays SDK-free and unit-testable with a stubbed adapter.

## D9 — Permission parity (FR-001/FR-002) — how it is guaranteed

**Decision**: Read tools call the same functions with the same viewer:
`ticket_service.get_ticket(viewer=user)` (403 on invisible),
`ticket_service.list_tickets(viewer=user, ...)` (scope applied by
`apply_scope`), `notification_service.list_for_user/unread_count(user)`.
Tools never receive raw ids past the service boundary checks. Integration
tests assert: invisible ticket → tool raises → assistant says it cannot
help; assistant-created ticket/comment produce byte-identical history rows
to a UI-created one (FR-004), including `source` staying `null` (board
parity precedent from 009).

## D10 — Frontend surface (Principle VIII; clarify Q2: full page)

**Decision**: `/assistant` route in `routes.tsx`, no `RequireRole` restriction
(every signed-in role), inside the existing `App` shell. TanStack Query:
`useAssistantMessages` (GET), `useSendAssistantMessage` (POST mutation,
invalidates the list), `useNewAssistantConversation` (DELETE mutation).
Working indicator from mutation `isPending` (FR-007, no streaming per
clarify). `PendingActionCard` renders the exact draft summary from the
response's structured `pending_action` field. Component tests: routed
identity (direct URL), refresh persistence, working indicator, rate-limit
and unavailable states, no cross-user leakage after sign-out (auth context).

## D11 — Alembic migration

**Decision**: `0008_assistant_conversation.py` creates `assistant_messages`
and `assistant_pending_actions` with upgrade + downgrade (constitution gate
3). ENUMs: message role (`user`/`assistant`) and action kind
(`create_ticket`/`add_comment`) as native MySQL ENUMs consistent with
existing models' style.

## D12 — Response contract for pending actions

**Decision**: `POST /api/assistant/messages` returns the persisted user
message, the assistant reply, and an optional structured `pending_action`
object (`kind`, and a typed payload: ticket draft fields or comment draft
fields) so the frontend renders the exact content being confirmed without
parsing prose. The prose summary in the assistant message remains the
human-readable confirmation text (FR-014's "exact content" is both).

---
**No NEEDS CLARIFICATION items remain.**
