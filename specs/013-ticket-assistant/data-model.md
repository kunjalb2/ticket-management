# Data Model: Ticket Assistant (feature 013)

**Date**: 2026-12-10 | Migration: `backend/alembic/versions/0008_assistant_conversation.py`

New entities only — no existing table gains a field (assumption: "this feature
introduces no new fields on existing entities").

## Entity: AssistantMessage

One row per chat utterance. The user's ongoing conversation is all rows for
their `user_id`; there is no separate conversation aggregate.

| Field | Type | Constraints | Notes |
|-------|------|-------------|-------|
| id | int PK autoincrement | — | |
| user_id | FK → users.id | NOT NULL, indexed | Owner; the only selector (one thread per user, FR-009) |
| role | ENUM('user','assistant') | NOT NULL | Distinguishes directions (FR-007) |
| content | TEXT | NOT NULL | Utterance text; assistant failure messages included |
| created_at | DATETIME | NOT NULL, server default now | Chronological order (ties broken by id) |

Relationships: N-1 → User. Deleted in bulk on "new conversation" (hard
delete, clarify Q5). Doubles as the rate-limit counter (research D5):
`COUNT(*) WHERE user_id=:uid AND role='user' AND created_at >= now()-60s`.

## Entity: AssistantPendingAction

At most one live row per user ("currently awaiting confirmation" store —
research D6). Proposed mutations are drafts; rows never carry execution
results (audit lives in `ticket_history`/comments per FR-004).

| Field | Type | Constraints | Notes |
|-------|------|-------------|-------|
| id | int PK autoincrement | — | |
| user_id | FK → users.id | NOT NULL, UNIQUE (one live per user) | |
| kind | ENUM('create_ticket','add_comment') | NOT NULL | Draft tool that created it |
| payload | JSON | NOT NULL | Typed draft, validated by the corresponding Pydantic model (see below) |
| status | ENUM('pending','confirmed','voided') | NOT NULL default 'pending' | State machine (research D3) |
| created_at | DATETIME | NOT NULL, server default now | Reset on supersede |

### Lifecycle / state transitions

- `pending` — created by a draft tool; rendered as the exact-content summary.
- `pending → pending` — user modifies content in their next message:
  payload replaced, `created_at` reset, new summary shown (FR-015).
- `pending → confirmed` — user's **immediate next message** is affirmative
  for this exact content → service layer executes via
  `ticket_service.create_ticket` / `comment_service.post_comment` in one
  transaction, then row is deleted (research D6).
- `pending → voided` — user's next message is a cancel **or any unrelated
  message** (clarify: stale "yes" never confirms) → row deleted; assistant
  tells the user how to re-request.
- Supersede — a new draft tool call while a row is live voids the old row.

### Payload shapes (typed, Pydantic-validated at creation)

- `create_ticket`: `{description: str, category_id: int, priority: TicketPriority}` — identical to `TicketCreate` (FR-016; this domain has no separate ticket `title` field — corrected during implementation); executed through `ticket_service.create_ticket` so default status and approval requirements apply unchanged.
- `add_comment`: `{ticket_id: int, body: str, is_question: bool}` — `ticket_id` re-checked for view access at execution time (FR-002); executed through `comment_service.post_comment` so notifications and audit are identical (FR-017).

## Existing entities read (no changes)

- **Ticket** — read via `ticket_service.get_ticket` / `list_tickets` with the
  signed-in user as viewer (permission parity, research D9).
- **TicketComment** — read via `comment_service.list_comments`; written only
  via `post_comment`.
- **Notification** — read via `notification_service.list_for_user` /
  `unread_count`; never marked read by the assistant (assumption).
- **TicketHistory** — rows produced by assistant-executed writes are
  byte-identical to UI-performed ones (`source: null`, same event types,
  same actor = signed-in user).

## Validation rules (from FRs)

- Message content: non-empty after strip; max length 8000 chars (schema
  validator, mirrors comment body limits).
- Rate limit: >10 user messages in 60 s → 429 before any model call (FR-022).
- Draft payloads: validated by the same Pydantic rules as the equivalent
  UI schemas (FR-016); failures surface as the identical validation errors.
- Deletion: "new conversation" deletes messages + pending action rows for
  the user atomically (FR-009, hard delete).
