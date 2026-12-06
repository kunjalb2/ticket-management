# HTTP API Contract Deltas: Ticket Kanban Board

**Feature**: `009-ticket-kanban-board` | **Date**: 2026-11-07

Authoritative contract deltas for frontend ↔ backend interaction
(Constitution Principle IV). **All changes are additive — no existing
request or response field changes meaning.** After implementation: restart
the backend, then run `npm run generate-api` in `frontend/` so all
TypeScript types derive from the regenerated `schema.d.ts`.

Authentication on every endpoint below: valid `tm_session` cookie
(`get_current_user`); 401 otherwise — unchanged.

---

## 1. `POST /api/tickets/{ticket_id}/status` — optional `source`

**Request** — `StatusChangeRequest` gains one optional field:

```json
{ "to_status": "on_hold", "source": "board" }
```

- `to_status` — unchanged, required.
- `source` — **optional**, absent or `"board"`. Any other value: 422
  (Pydantic `Literal` validation). Omitted by every existing caller; the
  ticket-detail status control never sends it.

**Behavior** (unchanged except where noted):

| Rule | Status |
|---|---|
| Permission: assigned member, Super Admin, or responsible Team Leader | unchanged — 403 with the existing message otherwise |
| State machine: `assert_transition` inside the locked transaction | unchanged — 409 naming the legal transitions |
| History row | unchanged shape; when `source = "board"`, `detail` is `{"source": "board"}` (new `StatusChangeDetail` payload); when omitted, `detail` stays `null` |
| **Notification (NEW)** | one `status_changed` notification to the other participant (actor = assignee → creator; actor = creator → assignee; never the actor, never leaders/admins; unassigned ticket + creator actor → none), message `"Ticket #{id} status changed to {status}"`, committed in the same transaction as the status + history write — applies to **every** status change, manual or board |

**Response 200** — `TicketOut`, unchanged shape.

**Errors** — unchanged: 401 / 403 (permission) / 404 (unknown ticket) /
409 (illegal transition). No new error cases are introduced by `source`.

## 2. `GET /api/tickets` — `awaiting_response` now populated

`TicketOut.awaiting_response` already exists (008) but was only computed by
the detail endpoint; list responses returned the default `false`. The list
endpoint now computes it for every returned ticket via one batched comments
query + the existing `compute_awaiting_response` rule — results are
identical to what `GET /api/tickets/{ticket_id}` would report.

Response shape is unchanged; only the previously-dead field now carries real
data. No new filters, no pagination change (still none, research D2).

## 3. `GET /api/notifications` — new `type` value

The notification list payload's `type` field may now be `"status_changed"`
in addition to `"comment"` and `"question"`. Message and metadata shape are
unchanged (`comment_id` is `null` for `status_changed` rows; `ticket_id` is
set). Frontend rendering of the new type is in scope for this feature.

## 4. No other endpoints change

The board reads tickets exclusively through `GET /api/tickets?assigned_to=…`
/ `?created_by=…` (feature 005 filters, server-scoped). There is **no**
`/api/tickets/board` endpoint and no endpoint exposes legal transitions —
the frontend drag-affordance map is a presentation constant, with the server
remaining the sole enforcement point for every mutation (research D2/D6).
