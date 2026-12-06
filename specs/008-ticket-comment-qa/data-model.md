# Data Model: Ticket Comment Q&A (feature 008)

**Date**: 2026-11-07 | **Spec**: [spec.md](./spec.md) | **Research**: [research.md](./research.md)

Two new tables + one enum extension, shipped in Alembic migration
`0006_ticket_comments_and_notifications.py` (upgrade and downgrade implemented;
no hand-edited schema — Constitution V).

---

## Entity: TicketComment

An immutable, plain-text comment attached to one ticket, attributed to one
author. Never updated or deleted by any code path (FR-009) — the model exposes
no update/delete service functions and none may be added.

| Field | Type (SQLAlchemy) | Constraints | Notes |
|---|---|---|---|
| `id` | `BigInteger` PK | autoincrement | consistent with tickets/history |
| `ticket_id` | `BigInteger` FK → `tickets.id` | NOT NULL, name `fk_ticket_comment_ticket` | ON DELETE behavior follows existing FK convention (restrict) |
| `author_id` | `BigInteger` FK → `users.id` | NOT NULL, name `fk_ticket_comment_author` | |
| `body` | `Text(5000)` | NOT NULL | trimmed, non-blank at the schema edge (FR-007/FR-008) |
| `is_question` | `Boolean` | NOT NULL, default `false` | FR-010 |
| `created_at` | `DateTime` | NOT NULL, `server_default=func.now()` | ordering key |

**Relationships**
- `ticket` → `Ticket` (many-to-one)
- `author` → `User` (many-to-one, `lazy="selectin"` — mirrors `TicketHistory.actor`,
  so `CommentOut.author: ActorSummary` serializes without lazy-load-in-async traps)

**Indexes** (`__table_args__`, InnoDB + utf8mb4 stated explicitly — overrides the
server's MyISAM default, same as existing models)
- `ix_ticket_comments_ticket_id` (`ticket_id`)
- `ix_ticket_comments_ticket_created` (`ticket_id`, `created_at`, `id`) — the only
  read shape: chronological thread fetch (research D9, no pagination v1)
- `ix_ticket_comments_author_id` (`author_id`)

**Validation rules** (enforced in `schemas/comment.py`, not the DB)
- `body` trimmed; blank/whitespace-only rejected (FR-007)
- `body` length 1..5000 after trim (FR-008)
- `is_question` optional, default false (FR-010)
- No edits: there is no `CommentUpdate` schema and must not be one

---

## Entity: Notification

A per-recipient record of a comment event concerning them. Written in the same
transaction as the comment that caused it (research D2). Read paths are always
scoped to the authenticated recipient — no cross-user access exists.

| Field | Type (SQLAlchemy) | Constraints | Notes |
|---|---|---|---|
| `id` | `BigInteger` PK | autoincrement | |
| `recipient_id` | `BigInteger` FK → `users.id` | NOT NULL, name `fk_notification_recipient` | |
| `type` | native `Enum(NotificationType)` | NOT NULL | `comment` \| `question` (FR-019) |
| `message` | `String(200)` | NOT NULL | rendered at write time (research D3) |
| `ticket_id` | `BigInteger` FK → `tickets.id` | NOT NULL, name `fk_notification_ticket` | deep-link target for the UI |
| `comment_id` | `BigInteger` FK → `ticket_comments.id` | NULL, name `fk_notification_comment` | source comment (null only if a future non-comment source reuses the table) |
| `is_read` | `Boolean` | NOT NULL, default `false` | flipped only by the recipient (FR-024) |
| `created_at` | `DateTime` | NOT NULL, `server_default=func.now()` | list ordering |

**Relationships**
- `recipient` → `User` (many-to-one, selectin)
- `ticket` → `Ticket` (many-to-one, selectin — needed for the deep link + summary)

**Indexes**
- `ix_notifications_recipient_unread` (`recipient_id`, `is_read`) — unread count (research D8)
- `ix_notifications_recipient_created` (`recipient_id`, `created_at`, `id`) — list (recent first)
- `ix_notifications_ticket_id` (`ticket_id`)

**State transitions**: `is_read` false → true, one-way, only via
`notification_service.mark_read` for the owning recipient. Nothing else on a
notification row ever changes.

---

## Enum extension: `HistoryEventType` (existing model, `ticket_history.py`)

- New member: `commented = "commented"` (FR-006).
- Migration alters the MySQL native enum on `ticket_history.event_type` to
  include `commented` (research D5).
- Comment history entries: `event_type=commented`, `actor_id=author`,
  all status/assignee fields NULL, `detail={"comment_id": <id>}`.

## Schema extension: `CommentedDetail` (Pydantic, `schemas/ticket.py`)

Typed payload for the `detail` JSON on `commented` history rows (pattern from
feature 004's `AiRecommendationDetail`):

```
CommentedDetail { comment_id: int }
```

`TicketHistoryOut.detail` union becomes
`AiRecommendationDetail | AiFallbackDetail | CommentedDetail | None`. Server-side
AI-detail filtering (existing behavior) must keep excluding `commented` rows from
the AI-detail filter path — filtering applies to `ai_assigned`/`ai_fallback`
event types only.

---

## Derived state (NOT stored): awaiting_response

Computed at read time from comments (research D1):

```
for each comment C where C.is_question:
    respondent = ticket.created_by            # unless C.author_id == ticket.created_by
              or ticket.assigned_to           # when C.author_id == ticket.created_by
    if respondent exists and respondent posted no comment after C:
        ticket is "awaiting response"
```

- Tie-break "after": `(created_at, id)` strictly greater than the question's.
- Any comment by the respondent clears that respondent's questions (FR-015) —
  including an unflagged one; leaders' comments never clear (research D1).
- Creator-asked question on an unassigned ticket: no respondent exists → never
  awaiting (FR-016).
- Exposed as `awaiting_response: bool` on the ticket detail payload
  (`TicketOut` gains the additive field), so the frontend renders the indicator
  without recomputing.

## Entity relationship summary

```
User 1──* TicketComment *──1 Ticket 1──* TicketHistory (event_type=commented)
User 1──* Notification *──1 Ticket
```

## Migration plan (0006)

**Upgrade**: create `ticket_comments`, create `notifications`, alter
`ticket_history.event_type` enum to add `commented`. Both new tables InnoDB +
utf8mb4 explicitly.

**Downgrade**: drop `notifications`, drop `ticket_comments`, restore the prior
`event_type` enum. Safe because rows referencing the tables are dropped with
them; old code reading a `commented` string value only occurs during the window
where new code is deployed and the DB not yet downgraded (acceptable — standard
deploy order: migrate, then deploy).
