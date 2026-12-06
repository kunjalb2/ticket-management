# HTTP API Contract: Ticket Comment Q&A

**Feature**: `008-ticket-comment-qa` | **Date**: 2026-11-07

Authoritative contract for frontend ↔ backend interaction (Constitution
Principle IV). The live OpenAPI schema at `/openapi.json` reflects these routes;
after implementation, restart the backend and run `npm run generate-api` in
`frontend/` so all TypeScript types derive from the regenerated `schema.d.ts`.

**Visibility rule (applies to every comments endpoint)**: the caller must have
existing ticket view access per the feature-005 scoping — enforced by reusing
`ticket_service.get_ticket`, which raises 404 (unknown ticket) / 403 (known
ticket, no view access). Comment access is never broader than ticket view
access (spec FR-002).

**Authentication**: all endpoints require a valid `tm_session` cookie
(`get_current_user`); 401 otherwise.

---

## Comments

### `GET /api/tickets/{ticket_id}/comments`

Returns the full comment thread in chronological order (ascending
`created_at`, tie-break ascending `id`). No pagination in v1 (research D9).

**Response 200** — `CommentOut[]`:

```json
[
  {
    "id": 41,
    "body": "Could you share your OS, network type, and the exact time the VPN failed?",
    "is_question": true,
    "author": { "id": 7, "full_name": "Rahul Verma", "role": "team_member" },
    "created_at": "2026-11-07T10:15:00Z"
  }
]
```

- `author` reuses the existing `ActorSummary` shape (`id`, `full_name`, `role`;
  role values as in `TicketOut`).
- `is_question` drives the Question badge; awaiting-response is computed from
  the thread (research D1) and surfaced on the ticket detail payload, not here.

**Errors**

| Status | When |
|---|---|
| 401 | Not authenticated |
| 403 | Ticket exists, caller lacks view access |
| 404 | Ticket does not exist |

### `POST /api/tickets/{ticket_id}/comments`

Posts a comment. Any role with ticket view access may post (creator, assigned
support member, scoped Team Leader, Support Team Leader, Super Admin) — there
is no read-only commenting tier (spec FR-001). Creates, in one transaction
(research D2): the comment row, a `commented` audit-history entry, and — per
the participant rule (research D3) — notification rows for the other direct
participant. No edit/delete endpoints exist and none may be added (FR-009).

**Request** — `CommentCreate`:

```json
{ "body": "Windows 11, corporate Wi-Fi, failed at 14:32 IST.", "is_question": false }
```

- `body`: string, 1..5000 characters after trim; blank/whitespace-only
  rejected (FR-007/FR-008).
- `is_question`: optional boolean, default `false` (FR-010).

**Response 201** — `CommentOut` (shape as above).

**Errors**

| Status | When |
|---|---|
| 401 | Not authenticated |
| 403 | Ticket exists, caller lacks view access |
| 404 | Ticket does not exist |
| 422 | Validation failure (blank body, > 5000 chars) — FastAPI request-validation semantics |

**Side effects (same transaction, no additional endpoints)**

- `ticket_history` gains an entry: `event_type="commented"`,
  `actor_id=author`, `detail={"comment_id": <id>}` (research D4).
- Notification to the other direct participant (research D3):
  - author is the ticket creator → notify `assigned_to` (when assigned);
  - author is anyone else → notify `created_by`;
  - `type="question"` when `is_question=true` and the recipient is the ticket
    creator, else `type="comment"`.
  - Team Leaders / Super Admins never receive these notifications (FR-021).

---

## Ticket detail extension

### `GET /api/tickets/{ticket_id}` (existing endpoint — additive field)

`TicketOut` gains an additive response field:

```json
{ "...": "existing fields", "awaiting_response": true }
```

- `true` while at least one Question's expected respondent (ticket creator, or
  the assignee when the creator asked) has posted no comment after that
  question (FR-014/FR-015; computation per research D1).
- `false` when no questions are outstanding, including the unassigned-ticket
  creator-question case (FR-016).
- Additive change — non-breaking for existing clients; flagged for the
  contract review per quality gate 4.

---

## Notifications

All endpoints are recipient-scoped: only the authenticated user's own
notifications are ever readable or mutable. There is no admin/notification
access for other users' notifications.

### NotificationOut

```json
{
  "id": 312,
  "type": "question",
  "message": "New question on your ticket #16",
  "ticket_id": 16,
  "comment_id": 41,
  "is_read": false,
  "created_at": "2026-11-07T10:15:00Z"
}
```

- `type`: `"comment"` | `"question"` (FR-019 — `question` is only ever
  produced for the ticket creator, research D3).
- `message`: human-readable, rendered at write time (research D3).

### `GET /api/notifications`

The authenticated user's notifications, most recent first
(`created_at` descending, tie-break `id` descending), with the unread count.

**Response 200** — `NotificationListOut`:

```json
{
  "items": [ { "id": 312, "type": "question", "...": "..." } ],
  "unread_count": 2
}
```

**Errors**

| Status | When |
|---|---|
| 401 | Not authenticated |

### `GET /api/notifications/unread-count`

Lightweight count for the shell badge (research D8; polled by the frontend).

**Response 200** — `UnreadCountOut`:

```json
{ "unread_count": 2 }
```

**Errors**

| Status | When |
|---|---|
| 401 | Not authenticated |

### `POST /api/notifications/{notification_id}/read`

Marks one of the caller's own notifications as read (one-way; FR-024).

**Response 200** — the updated `NotificationOut`.

**Errors**

| Status | When |
|---|---|
| 401 | Not authenticated |
| 404 | Notification does not exist **or belongs to another user** (indistinguishable — no existence leak, research D10) |

There is deliberately no delete endpoint and no mark-all-read in v1
(research D10 — additive later).

---

## Contract change summary (for review per quality gate 4)

- **New endpoints**: `GET/POST /api/tickets/{ticket_id}/comments`,
  `GET /api/notifications`, `GET /api/notifications/unread-count`,
  `POST /api/notifications/{notification_id}/read`.
- **Additive response field**: `TicketOut.awaiting_response` (non-breaking).
- **Additive enum value**: `HistoryEventType.commented` (non-breaking for
  consumers that treat it as a string; frontend `EVENT_LABEL` map must gain a
  label — build-time exhaustive record will flag it).
- **New history detail payload**: `CommentedDetail` in the `TicketHistoryOut.detail`
  union (additive).
- **Breaking changes**: none.
