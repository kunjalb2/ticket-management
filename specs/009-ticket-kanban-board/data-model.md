# Data Model: Ticket Kanban Board

**Feature**: `009-ticket-kanban-board` | **Date**: 2026-11-07

**Headline**: this feature adds **no new tables and no new columns**. The
only schema change is extending the native MySQL enum
`notifications.type` with a `status_changed` value (migration `0007`).
Everything else is a projection of existing entities.

---

## Changed entities

### `Notification` (existing — `backend/app/models/notification.py`)

| Aspect | Change |
|---|---|
| `type` | `NotificationType` gains `status_changed` (native enum → migration `0007` upgrades and downgrades cleanly) |
| `recipient_id` | unchanged rule — the **other direct participant**: status-change actor is the assignee → creator; actor is the creator → assignee. Never the actor, never leaders/admins (mirrors `recipients_for_comment`) |
| `message` | rendered at write time, e.g. `"Ticket #42 status changed to on_hold"` (200-char limit holds: longest status is `in_progress`) |
| `ticket_id` | set (existing FK) |
| `comment_id` | **NULL** — the column was made nullable in 008 precisely for a future non-comment source; this is that source |

### `TicketHistory` (existing — written, not altered)

Board-triggered status changes append a `status_changed` row exactly like a
manual change:

```
event_type   = status_changed
actor_id     = the performing Support member
from_status  = previous status
to_status    = target status
detail       = {"source": "board"}      ← new typed payload, ONLY for board drags
```

`detail` is the existing JSON column; the payload is typed at the edge by a
new Pydantic `StatusChangeDetail { source: str }` added to the
`TicketHistoryOut.detail` union. Manual changes (no `source`) write
`detail = NULL` — byte-identical to today's rows. **No migration** (JSON
column + `status_changed` enum value both pre-exist).

## Untouched entities (referenced by the board)

- **`Ticket`** — no column, status value, or transition rule changes. The
  state machine (`TRANSITIONS`) is consumed, never extended.
- **`TicketComment`** — read (batched) to compute `awaiting_response` via
  the existing pure `compute_awaiting_response`; computed, never stored.

## Migration

`0007_notification_status_changed_type.py`:

- **Upgrade**: `ALTER TABLE notifications MODIFY type ENUM('comment','question','status_changed') ...` preserving the existing charset/engine.
- **Downgrade**: modify back to the two original values (fails if
  `status_changed` rows exist — acceptable: downgrade assumes the feature's
  rows are gone, matching how enum extensions are reversed elsewhere).
- No data migration, no backfill: notifications exist only from launch.

## Presentation model (not persisted)

**Support board columns** (draggable), from tickets where
`assigned_to = me`, statuses filtered to:

| Column | Status | Cards |
|---|---|---|
| Open | `open` | draggable → `in_progress` |
| In Progress | `in_progress` | draggable → `on_hold`, `done` |
| On Hold | `on_hold` | draggable → `in_progress`, `done` |
| Done | `done` | terminal — not draggable |

`pending_approval` / `rejected` tickets are excluded from the query results
client-side grouping (they can be assigned but are not actionable — spec
FR-003).

**Member board columns** (read-only), from tickets where `created_by = me`,
all six statuses: `pending_approval`, `open`, `in_progress`, `on_hold`,
`done`, `rejected` — ordered left-to-right as the ticket's journey
(spec FR-004). No drag sources or drop targets are registered in this mode.

## Validation rules (unchanged, restated for tasks.md test targets)

1. `change_status` permission: assigned member / Super Admin / responsible
   Team Leader (existing) — the board adds nothing and bypasses nothing.
2. `assert_transition` inside the locked transaction (existing) — an invalid
   drop is a 409 naming legal transitions.
3. Notification + history row commit atomically with the status write.
4. `awaiting_response` batched computation must produce identical results to
   per-ticket detail computation (property to assert in tests).
