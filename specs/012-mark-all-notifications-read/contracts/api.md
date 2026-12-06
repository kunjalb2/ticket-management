# API Contract: Mark All Notifications Read

**Feature**: 012-mark-all-notifications-read | **Date**: 2026-12-06

Adds one endpoint to the existing `notifications` tag. All other `/api/notifications` endpoints are unchanged. After implementation, restart the backend and run `npm run generate-api` so `frontend/src/api/schema.d.ts` reflects this contract (constitution Principle IV).

## POST /api/notifications/read-all

Marks **all** unread notifications belonging to the authenticated user as read, in a single transaction. Idempotent: if the user has no unread notifications, succeeds with `marked_count: 0` and changes nothing.

**Auth**: Requires an authenticated session (`tm_session` cookie). Any role. Unauthenticated → `401` (same envelope as existing endpoints).

**Request body**: none.

**Request**

```http
POST /api/notifications/read-all HTTP/1.1
Cookie: tm_session=<token>
```

**Response `200 OK`**

```json
{
  "marked_count": 12,
  "unread_count": 0
}
```

| Field | Type | Meaning |
|-------|------|---------|
| `marked_count` | int | Number of the user's notifications flipped from unread → read by this call. `0` when there was nothing unread (still a success). |
| `unread_count` | int | The user's unread count after the operation — always `0` on success. Returned so consumers can treat the payload as self-describing (consistent with `GET /unread-count`). |

**Error responses**

| Status | When |
|--------|------|
| `401 Unauthorized` | No valid session cookie. |

No `404` case exists: unlike the per-item route, the bulk operation has no row addressing, so an empty match is a valid success. No `403` case: all authenticated users own notifications.

**Never returned**: any other user's data. The operation is scoped to `recipient_id == current_user.id` at the query level; this is the authorization boundary, not an additive check.

## Contract notes

- Read state produced here is indistinguishable from `POST /api/notifications/{notification_id}/read` state — same `is_read` column, no separate "bulk-read" marker (spec FR-011).
- Clients are expected to refresh `GET /api/notifications` and `GET /api/notifications/unread-count` after a successful call rather than deriving counts from `marked_count` (the existing frontend invalidation namespace covers both).
- OpenAPI operation id (as generated): `mark_all_notifications_read_api_notifications_read_all_post`; frontend calls it via `api.POST("/api/notifications/read-all")` from the regenerated `schema.d.ts`.
