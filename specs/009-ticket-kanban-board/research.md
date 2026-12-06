# Research: Ticket Kanban Board

**Feature**: `009-ticket-kanban-board` | **Date**: 2026-11-07

All unknowns were resolved by direct codebase inspection (no external
research tasks remained after inspection — the technical stack is fixed by
the constitution). Decisions D1..D7 below; each names the spec requirement
it serves.

---

## D1 — Drag-and-drop library usage: `@dnd-kit/core` only (no sortable)

**Decision**: Add `@dnd-kit/core` as the sole new frontend dependency and
build the board with `DndContext` + `useDraggable` (cards) + `useDroppable`
(columns), with the built-in `KeyboardSensor` for FR-019.

**Rationale**: The board's drop semantics are card→column (status change);
card order **within** a column is not persisted anywhere (spec Key Entities:
the board is a projection, no layout state). `@dnd-kit/sortable` exists to
manage intra-list ordering — installing it would add machinery for behavior
the product does not have (Constitution I: speculative generality rejected).

**Alternatives considered**:
- `@dnd-kit/core` + `@dnd-kit/sortable` (user's literal list): kept out of
  `package.json` for the reason above; adding it later is a trivial
  dependency bump if intra-column reordering is ever specced.
- react-beautiful-dnd: explicitly deprecated — rejected (user input).
- Lower-level pointer-event implementations: rejected (manual accessibility
  cost contradicts FR-019 and Constitution I).

## D2 — Board data source: reuse `GET /api/tickets`, no new endpoint

**Decision**: The board loads via the existing list endpoint with filters
already shipped by feature 005: Support board uses
`GET /api/tickets?assigned_to={me}` (then grouped client-side by the four
actionable statuses), Member board uses `GET /api/tickets?created_by={me}`
(grouped across all six statuses). Server-side `apply_scope` already
guarantees a member only ever sees created-or-assigned tickets, so the
filters cannot widen visibility.

**Rationale**: A dedicated `GET /api/tickets/board` endpoint would duplicate
an existing scoped, filtered query for no capability gain (Constitution I/IV).

**Board-variant selection**: the current user's `UserPublic.team.name`
(case-insensitive `"Support"` — same convention as
`skill_profile_service.SUPPORT_TEAM_NAME`) selects the draggable Support
board; any other team (or no team) gets the read-only creator board. The
server remains the permission authority for every mutation regardless of
which board rendered the drag (FR-008's "no new permission path" holds by
construction).

## D3 — Unanswered-question indicator on cards: batched list computation

**Decision**: Extend the existing `GET /api/tickets` list handler to
populate the already-defined `TicketOut.awaiting_response` field (currently
`False` for list responses; only the detail endpoint computes it). One
batched query fetches all comments for the returned ticket ids; rows are
grouped per ticket and run through the existing pure
`comment_service.compute_awaiting_response`.

**Rationale**: Per-card detail calls would be N+1; duplicating the rule
client-side would drift from the server's computed semantics. Batched
computation reuses the single pure function (Constitution VI) and is one
extra query per list call — bounded by the same query the detail endpoint
already does, per ticket.

**Alternatives considered**: new `/board` endpoint computing the flag
(rejected — D2); three-value `UnansweredDetail` payload union (rejected —
over-modeling a boolean).

## D4 — "Changed via board" audit note: optional `source` on the existing status action

**Decision**: `StatusChangeRequest` gains an optional
`source: Literal["board"] | None = None`. When present,
`ticket_service.change_status` writes the existing `status_changed` history
event with `detail = {"source": "board"}` serialized through a new typed
`StatusChangeDetail(BaseModel)` payload, added to the `TicketHistoryOut.detail`
union alongside `AiRecommendationDetail`/`AiFallbackDetail`/`CommentedDetail`.

**Rationale**: The spec requires history entries structurally identical to
manual changes with only a method note (FR-011). The `detail` JSON column
and the typed-payload-at-the-edge pattern already exist (features 004/008),
so this needs **no migration and no new event type**. Omitting `source`
(the detail view's status control) produces byte-identical history rows to
today.

## D5 — Status-change notifications: net-new (spec dependency gap)

**Decision**: Introduce the status-change notification flow in this feature:
- `NotificationType` gains `status_changed` → **migration `0007`** (ALTER the
  native MySQL enum; upgrade + downgrade).
- `notification_service.create_for_status_change(db, ticket, actor,
  to_status)` mirrors the participant rule already encoded in
  `recipients_for_comment`: actor is the assignee → notify the creator;
  actor is the creator → notify the assignee; never the actor themself,
  never leaders/admins. Unassigned-ticket status changes by a creator notify
  nobody (no participant to ping).
- Message rendered at write time (008 convention): e.g.
  `"Ticket #42 status changed to on_hold"`.
- Called from inside `ticket_service.change_status`'s existing locked
  transaction, so history row + notification commit atomically (same shape
  as 008's comment flow). Because it hooks the **service**, manual status
  changes and board drags notify identically (FR-012 parity by construction).

**Rationale**: The spec assumed this flow existed ("already defined in 005
for status changes"); inspection shows `notification_service` only handles
comments. Building it in the service layer is the minimal path that
satisfies FR-012 for both input methods at once. Flagged in plan.md
Complexity Tracking.

## D6 — Drag-affordance transition map: typed frontend constant, server enforces

**Decision**: `features/tickets/board/boardRules.ts` exports a typed
`ALLOWED_TARGETS: Record<SupportBoardStatus, TicketStatus[]>` mirroring
`ticket_state_machine.TRANSITIONS` for the four board statuses (open →
[in_progress]; in_progress → [on_hold, done]; on_hold → [in_progress, done];
done → []). Columns not in a card's allowed set render with a disabled drop
affordance during drag; drops there are also simply not accepted.

**Rationale**: There is no `GET /legal-transitions` endpoint, and adding one
for a purely visual affordance is over-engineering. The **server remains the
single enforcement point**: any stale/incorrect affordance still results in
the existing 409 ("legal next status: …") or 403, which the optimistic UI
treats as revert-with-message (FR-010/FR-014). Drift risk is therefore a
cosmetic UX risk, never a correctness one.

## D7 — Optimistic move + rollback: TanStack Query `onMutate` pattern

**Decision**: `useBoardTickets` keeps tickets grouped by status in the
`[TICKETS_KEY, "board", variant]` query. The drag handler:
1. `onMutate`: snapshot the previous grouped data, patch the card into the
   target column, return `{previous}` as rollback context;
2. mutation: existing `useChangeStatus` call extended with the optional
   `source: "board"` (D4);
3. `onError`: roll back to `{previous}` + error toast with the server's
   `detail` message (409 names the legal transitions; 403 names the
   permission rule — satisfying FR-010's "explains why");
4. `onSuccess`: success toast, invalidate `[TICKETS_KEY]` (also refreshes
   the list page and notification counts downstream).
A drop back into the origin column short-circuits before `onMutate` — no
request, no toast (FR-013).

**Rationale**: This is TanStack Query's documented optimistic-update
pattern, already the repo's server-state layer (constitution stack list) —
no new state-management abstraction.
