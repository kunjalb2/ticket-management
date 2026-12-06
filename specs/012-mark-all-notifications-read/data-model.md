# Phase 1 Data Model: Mark All Notifications Read

**Feature**: 012-mark-all-notifications-read | **Date**: 2026-12-06

## Schema changes

**None.** No new tables, no new columns, no enum extensions, no index changes. The feature is a behavioral operation over the existing `notifications` table (migration `0006_ticket_comments_and_notifications.py`).

## Entities (existing, referenced)

### Notification (`app/models/notification.py`)

The only entity touched. Only its `is_read` flag flips.

| Field | Relevance to this feature |
|-------|---------------------------|
| `id` | Not used by the bulk path (no per-row addressing). |
| `recipient_id` | **The scope filter** — bulk UPDATE matches `recipient_id == current_user.id` only (FR-002, FR-010). FK → `users.id`. |
| `type` | Unaffected (`comment` / `question` / `status_changed` rows are all eligible for bulk read). |
| `message` | Unaffected — rendered at write time, never rewritten. |
| `ticket_id` / `comment_id` | Unaffected — no ticket or comment mutation. |
| `is_read` | **The only mutated field**: `False → True` for every matching row of the acting user. |
| `created_at` | Unaffected — ordering key for the list, never modified. |

**Indexes serving the new operation** (already exist):
- `ix_notifications_recipient_unread (recipient_id, is_read)` — exact cover for the bulk UPDATE's `WHERE` clause and for `unread_count`.
- `ix_notifications_recipient_created (recipient_id, created_at, id)` — serves the list refetch after invalidation.

## Derived value: Unread notification count

Not a stored entity — computed via `COUNT(*) WHERE recipient_id = user AND is_read = FALSE` (`notification_service.unread_count`, unchanged). It drives:

1. The header bell badge (30s poll, feature 008) — refreshed via query invalidation after mark-all (FR-006).
2. The new button's disabled state on `/notifications` (FR-003/004/005): `disabled ⇔ items.length == 0 OR unread_count == 0`.

## State transitions

Per notification: `is_read: False → True` (terminal — nothing ever sets a read notification back to unread). Bulk operation applies the same transition to a *set* of rows. The "read" state is identical to per-item mark-read state — indistinguishable downstream (FR-011).

## Validation rules

- No request body ⇒ no request validation; the endpoint takes no payload.
- Response validated by new schema `MarkAllReadOut`:
  - `marked_count: int` — rows the UPDATE matched and flipped (≥ 0; 0 = idempotent no-op success, FR-008).
  - `unread_count: int` — post-operation count for the acting user (always 0 on success).

## Relationships & authorization invariants (unchanged)

- A notification belongs to exactly one recipient; the recipient filter *is* the authorization boundary — no role check, no cross-user read path (mirrors `mark_read`'s indistinguishable-404 model; for bulk there is no 404 case: an empty match is a valid success).
- No audit history, no notifications-to-other-users, no ticket writes result from this operation (spec Assumptions).
