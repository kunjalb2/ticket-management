# Research: Ticket Comment Q&A (feature 008)

**Date**: 2026-11-07 | **Status**: Complete — no NEEDS CLARIFICATION items remain
(the one open question was resolved in /speckit-specify: notification foundation is confirmed new scope).

Technical context is fixed by the constitution (FastAPI/SQLAlchemy/MySQL/React/
TanStack Query), so research focuses on design decisions (D1–D12) grounded in the
existing codebase.

---

## D1 — Awaiting-response: computed, not stored

**Decision**: The "Awaiting response" state is **computed at read time** from the
comment ordering. For each `is_question=True` comment, the expected respondent is:
the ticket creator, unless the question author IS the creator, in which case the
assigned support member (`ticket.assigned_to`). The question is unanswered iff the
expected respondent has posted **no comment** (any comment) with `created_at` (and
id, for tie-breaks) after the question. The ticket detail payload exposes a single
derived boolean `awaiting_response` (true while ≥ 1 question is unanswered).

**Rationale**: No mutable state to keep consistent, no write-path branching
(Simplicity I). A creator reply by definition comes after the question
chronologically. Leader/bystander comments never clear a question — only the
expected respondent's comment does, per FR-015.

**Alternatives considered**: a stored `answered_at` flag on the question comment
(rejected: needs an update path on an otherwise immutable table, and re-ask
scenarios get messy); a separate `ticket_qa_state` row (rejected: speculative
generality for a derivable boolean).

## D2 — Comment posting is one transaction: comment + history + notifications

**Decision**: `comment_service.post_comment` writes the `ticket_comment` row, the
`ticket_history` entry (`event_type=commented`), and any notification rows **in a
single transaction/commit** (FR-031). FR-032 is satisfied structurally: in-app
notifications are DB rows, not external deliveries — there is no channel that can
fail after commit. No background task (contrast with feature 004's AI task):
recipient computation is two FK reads, cheap enough to stay on the request path.

**Rationale**: Atomicity without a task queue or outbox pattern (Simplicity I).
The AI-assignment background-task seam exists because OpenAI calls are slow and
fallible; a notification insert is neither.

**Alternatives considered**: background task + `_factory` seam like 004 (rejected:
adds indirection for a trivial insert, and breaks FR-031's atomicity guarantee);
outbox table (rejected: YAGNI — no external delivery exists).

## D3 — Notification recipient rule (single function, unit-tested)

**Decision**: `notification_service.recipients_for_comment(ticket, author) → list[int]`
returns:
- if `author.id == ticket.created_by` → `[ticket.assigned_to]` (if assigned)
- otherwise → `[ticket.created_by]`

Self-notification is impossible by construction (the author is never the output).
Leaders/Super Admins never appear (FR-021). Unassigned ticket + creator author →
empty list (FR-022). Notification type: `question` when the comment's
`is_question` is true AND the recipient is the ticket creator; otherwise `comment`.
Message strings are built at write time ("New question on your ticket #16" /
"New comment on ticket #16") and stored on the row — no templating at read time.

**Rationale**: Matches FR-018/019/020/021/022 exactly; one pure-ish function is
trivially unit-testable (Test-First III). Storing the rendered message keeps reads
dumb and history-stable even if wording changes later.

**Alternatives considered**: notifying all viewers (rejected: FR-021 explicitly
forbids); @mention targeting (out of scope per spec).

## D4 — Audit history integration: reuse `detail` JSON, no schema change to ticket_history

**Decision**: Add `commented` to `HistoryEventType`. The comment history entry
sets `actor_id=author`, all status/assignee fields NULL, and
`detail = {"comment_id": <id>}` typed as a Pydantic `CommentedDetail` payload at
the schema edge (same pattern as feature 004's AI detail payloads). The existing
`TicketHistoryOut.detail` union gains `CommentedDetail`.

**Rationale**: Reuses the established typed-JSON-detail seam (feature 004) without
a new column or migration on `ticket_history`. History stays append-only
(FR-009-aligned; the model already has no update path).

**Alternatives considered**: a `comment_id` column on `ticket_history` (rejected:
column used by exactly one event type; JSON detail already exists and is typed at
the boundary).

## D5 — Migration: single `0006_ticket_comments_and_notifications.py`

**Decision**: One Alembic migration creating both tables (`ticket_comment`,
`notification`) and — because MySQL native enums require a `MODIFY` — altering the
`ticket_history.event_type` native enum to include `commented`. InnoDB + utf8mb4
stated explicitly on both new tables (overrides `Base` server default of MyISAM,
same as existing models). `downgrade()` drops the tables and restores the prior
enum. A `commented` enum value is backwards-compatible to *read* (old code
renders it as a string), so upgrade-then-downgrade is clean.

**Rationale**: One migration per feature matches 0005's precedent
(two concerns, one coherent feature). Hand-edited schemas are prohibited
(Constitution V).

**Alternatives considered**: two migrations (rejected: no independent deploy
value); storing event types as strings (rejected: breaks the typed enum pattern
used across the codebase).

## D6 — Comment model shape

**Decision**:

| column | type | notes |
|---|---|---|
| id | BigInteger PK | consistent with tickets/history |
| ticket_id | BigInteger FK → tickets.id, NOT NULL | indexed |
| author_id | BigInteger FK → users.id, NOT NULL | indexed; `author` selectin relationship (mirrors history's `actor`) |
| body | Text(5000), NOT NULL | trimmed, non-blank at the schema edge (TicketCreate validator pattern) |
| is_question | Boolean, NOT NULL, default false | |
| created_at | DateTime, server_default now() | ordering key; tie-break on id |

No `updated_at` — comments are immutable. Composite index
`(ticket_id, created_at, id)` serves the chronological read; no other query shape
exists in v1 (no pagination, D11).

**Alternatives considered**: polymorphic comments on other entities (rejected:
YAGNI — only tickets have comments).

## D7 — Notification model shape

**Decision**:

| column | type | notes |
|---|---|---|
| id | BigInteger PK | |
| recipient_id | BigInteger FK → users.id, NOT NULL | indexed with read flag |
| type | native Enum(`comment`, `question`), NOT NULL | |
| message | String(200), NOT NULL | rendered at write time (D3) |
| ticket_id | BigInteger FK → tickets.id, NOT NULL | deep-link target |
| comment_id | BigInteger FK → ticket_comments.id, NULL allowed | source of the ping |
| is_read | Boolean, NOT NULL, default false | |
| created_at | DateTime, server_default now() | |

Index `(recipient_id, is_read)` for the unread count; `(recipient_id,
created_at desc, id desc)` shape via `(recipient_id, created_at, id)` for the
list. No uniqueness constraint — every comment legitimately produces a new row.

**Alternatives considered**: JSON payload + client-side rendering (rejected:
message stability and simplicity of reads); per-viewer fan-out rows for
leaders (rejected: FR-021).

## D8 — Unread count: dedicated endpoint, light polling

**Decision**: `GET /api/notifications/unread-count` returns
`{"unread_count": int}`. The `NotificationBell` polls it with TanStack Query
(`refetchInterval: 30_000`, refetch on window focus — standard TanStack
behavior, no custom sockets). `GET /api/notifications` also returns the count
alongside items so the page render is consistent without an extra round trip.

**Rationale**: 30s polling is imperceptible for "you got a reply" latency in a
non-realtime product (typing indicators are out of scope) and keeps the backend
free of SSE/WebSocket machinery (Simplicity I; Constitution V's scalability
concern is nil — the query is a single indexed count).

**Alternatives considered**: WebSocket/SSE push (rejected: real-time scope is
explicitly out); deriving the badge from a cached list query (rejected: stale
badge across navigations).

## D9 — Comment API shape and validation

**Decision**:
- `CommentCreate { body: str (1..5000, trimmed, non-blank), is_question: bool =
  false }` — trim/blank validation identical in style to `TicketCreate` (FR-007).
- `CommentOut { id, body, is_question, author: ActorSummary, created_at }` —
  reuses the existing `ActorSummary` (id, full_name, role) so the UI renders
  "Rahul Verma (Support)" with zero new schema types (FR-005).
- List endpoint returns comments ascending by `(created_at, id)`; no pagination
  in v1 (consistent with `list_tickets`, research D8 of feature 005).

**Alternatives considered**: pagination from day one (rejected: no evidence of
200+ comment threads; can be added additively).

## D10 — Notifications API shape

**Decision**:
- `GET /api/notifications` → `{ items: NotificationOut[], unread_count: int }`
  (recipient-scoped server-side; most recent first).
- `POST /api/notifications/{id}/read` → 200 `NotificationOut`; 404 when the id
  does not exist **or belongs to another user** (indistinguishable 404 — no
  existence leak).
- `GET /api/notifications/unread-count` → `{ unread_count: int }`.
- `NotificationOut { id, type, message, ticket_id, comment_id, is_read,
  created_at }`.

**Alternatives considered**: `mark-all-read` (deferred — FR-024 requires single
read marking only; additive later).

## D11 — Visibility: one predicate, zero duplication

**Decision**: `comment_service` reuses `ticket_service.get_ticket(db, viewer,
ticket_id)` for both list and post — it already raises 404 (missing) / 403
(no `_can_see_ticket`) with exactly the semantics of FR-002. No new visibility
code is written anywhere. Notifications need no visibility check of their own:
rows are only ever readable by their recipient (server-scoped by
`get_current_user`).

**Rationale**: "Comment access must never be broader than ticket view access"
(FR-002) is achieved by construction — the same function is the gate.

**Alternatives considered**: duplicating the predicate in comment_service
(rejected: drift risk; Constitution VI).

## D12 — Frontend mounting

**Decision**:
- `CommentThread` renders as a new section on `TicketDetail`, below the existing
  History section; receives `ticket` + awaiting state as props (already-fetched
  detail data, no new route, FR-026).
- Composer: textarea + "Mark as question" toggle (checkbox styled as the
  existing badge/toggle idiom) + submit `Button` (loading variant for in-flight
  post, FR-028); success toast via `useToast` ("Comment added"); error toast
  preserving textarea content (mutation onError does not clear local state).
- Question badge: existing `Badge` component with a distinct color token;
  "Awaiting response" indicator likewise a `Badge` (warning color) on the ticket
  summary section (FR-014).
- `NotificationBell`: header button in `App.tsx` with unread badge; links to
  `/notifications` (new route in `routes.tsx`, refresh-safe, Principle VIII;
  component test asserts routed identity + refresh).
- `NotificationsPage`: list of `NotificationOut`, unread rows visually
  distinct, per-row "Mark as read" action, each row deep-links to
  `/tickets/:id`. TanStack Query mutations invalidate the unread-count and list
  queries.
- After backend endpoints change: restart backend, `npm run generate-api`, and
  all frontend types come from regenerated `schema.d.ts` via `api/client.ts`
  (Constitution II/IV).

**Alternatives considered**: notifications as a dropdown panel (rejected:
Principle VIII — a primary view needs a URL; a dropdown is also more state to
manage); routing comments to a separate page (rejected: FR-026 explicitly).

---

**No NEEDS CLARIFICATION items remain.** All decisions above are consistent with
the constitution (re-checked post-design in plan.md).
