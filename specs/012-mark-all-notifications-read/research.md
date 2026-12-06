# Phase 0 Research: Mark All Notifications Read

**Feature**: 012-mark-all-notifications-read | **Date**: 2026-12-06

The Technical Context contained no NEEDS CLARIFICATION markers — the stack is fixed by the constitution and the feature extends well-established feature-008 patterns. Research below records the design decisions that needed to be resolved against the existing code.

## D1: Endpoint shape — dedicated bulk route vs. looping per-item reads

**Decision**: New route `POST /api/notifications/read-all` with an empty body, returning a small typed summary payload.

**Rationale**: A single server-side bulk operation is one round trip and atomic; looping N `POST /{id}/read` calls from the frontend would be N requests, non-atomic, and racy with concurrent arrivals. The route is a sibling of the existing per-item route under the same `/api/notifications` prefix and requires no new router.

**Alternatives considered**:
- Loop per-item mark-read from the client — rejected: violates spec SC-005 spirit (N actions), non-atomic.
- Reuse `PATCH /api/notifications` with a filter body — rejected: over-general; YAGNI (Principle I), only one bulk operation is needed.

## D2: Route path — `/read-all` vs. `/mark-all-read` vs. collision check

**Decision**: `POST /api/notifications/read-all`.

**Rationale**: Consistent verb-last naming with the existing `POST /{notification_id}/read`. No routing ambiguity: the per-item route has two path segments (`/{notification_id}/read`), the new route has one static segment, and FastAPI matches them without conflict. Route ordering is still declared before… not required — but the static route is registered first for clarity.

**Alternatives considered**: `/mark-all-read` — rejected: purely cosmetic difference, reads less like the per-item sibling.

## D3: Implementation of the bulk update — bulk UPDATE vs. load-then-flip

**Decision**: A single SQLAlchemy `update()` statement filtered by `recipient_id == user.id AND is_read == false`, executed and committed in one transaction, returning the affected row count.

**Rationale**: O(1) round trips, O(rows matched) work in the DB, avoids loading entities into the session (no selectinload of `ticket`/`recipient` needed for a bulk flip — those relationships only matter for list serialization). The existing composite index `ix_notifications_recipient_unread (recipient_id, is_read)` already covers the filter exactly. `UPDATE` also implements FR-008 idempotency for free: zero matched rows ⇒ zero changes, still a success.

**Alternatives considered**:
- `select()` unread rows → set `is_read = True` on each → commit — rejected: loads every row into the ORM session for no benefit; slower and more memory for large unread counts (edge case: very large N).
- `correlated update ... synchronize_session` pitfalls — mitigated by using a Core-style `update()` with explicit `synchronize_session=False` execution options (no in-session objects are held).

## D4: Response payload — summary object vs. returning the updated list

**Decision**: New Pydantic schema `MarkAllReadOut { marked_count: int, unread_count: int }`.

**Rationale**: The page already holds the list (via `useNotifications`) and will invalidate it, so re-serializing the full list is redundant bandwidth. `marked_count` gives the UI/tests a verifiable result; `unread_count` is always 0 on success but is returned to keep the payload self-describing and consistent with `UnreadCountOut` consumers. Both fields are ints — trivially typed end to end (Principle II/IV).

**Alternatives considered**:
- Return `NotificationListOut` — rejected: duplicates data the client refetches via invalidation anyway.
- Return `204 No Content` — rejected: loses `marked_count`, weakening testability of SC-005.

## D5: Frontend state update — invalidation namespace reuse

**Decision**: New `useMarkAllRead` mutation that, on success, invalidates the existing `[NOTIFICATIONS_KEY]` namespace — exactly what `useMarkRead` already does.

**Rationale**: `[NOTIFICATIONS_KEY]` covers both `[NOTIFICATIONS_KEY, "list"]` (page) and `[NOTIFICATIONS_KEY, "unread-count"]` (header bell, 30s poll). One invalidation updates the button's disabled state (FR-004/FR-006), the unread pill count in the header, and the row highlighting, all without a full page reload and without any optimistic-write code to revert on failure (FR-009: on error, cached state remains accurate — the mutation simply doesn't invalidate).

**Alternatives considered**:
- Optimistic UI update with rollback — rejected: adds failure-revert machinery (Principle I) for a mutation that is already fast; spec FR-009 only requires accurate state on failure, which refetch-on-invalidations gives naturally.
- Manual cache patching (`setQueryData`) — rejected: three caches to patch (list, count, bell), more moving parts for no user-visible gain.

## D6: Button placement and disabled logic

**Decision**: A header-level `Button` aligned with the page `h1` ("Notifications" + "Mark all read" on one row), always rendered (except while loading), with `disabled={items.length === 0 || unread_count === 0}`.

**Rationale**: Placing it in the header row keeps it visible and discoverable in *all* three spec states (no notifications; only read; some unread) — including the empty-list state where the current page renders `EmptyState` instead of the list, so the button must live outside the list markup to satisfy FR-003 ("visible but disabled"). The disabled expression maps 1:1 to FR-003/FR-004/FR-005. The existing `Button` primitive already supports `loading` and `disabled`, so no new UI component is needed.

**Alternatives considered**: Render only when unread > 0 — rejected: violates FR-003/FR-004's explicit "visible but disabled" requirement.

## D7: Failure feedback

**Decision**: Surface mutation errors via the existing `ToastProvider` (`useToast`) as a non-blocking toast with a retry message; the button stays enabled because the unread count was never zeroed.

**Rationale**: Spec FR-009 requires non-blocking failure feedback and a retry path. The shell already provides `ToastProvider` + `useToast` (feature 006); notifications never left the loaded state, so the user can simply click again. No rollback logic exists to trigger.

**Alternatives considered**: Inline error text — rejected: nothing on the page changed on failure, so a toast near the viewport matches the established error pattern used elsewhere in the app.

## D8: Concurrency / cross-tab

**Decision**: No client-side locking; the server-side filtered UPDATE is naturally idempotent. Double-click prevention via `disabled` while the mutation is pending.

**Rationale**: Spec edge cases — rapid double activation is prevented while pending and harmless after (0 rows matched); notifications arriving mid-request between load and click are included because the UPDATE matches `is_read == false` at execution time, not at page-load time. Another open tab's stale view is corrected on its next 30s poll / refetch, which is the pre-existing behavior of the badge.

**Alternatives considered**: Pessimistic lock or version column — rejected: massive over-engineering for a monotonic read-flag flip (Principle I).

## D9: Authorization and scope

**Decision**: Endpoint depends on `get_current_user` only (no role restriction — every authenticated user owns notifications); the UPDATE's `recipient_id` filter provides the scope.

**Rationale**: Mirrors the existing per-item `mark_read` authorization model exactly (FR-002, FR-010, US-3). There is no cross-user path: the filter is the authorization. Signed-out requests fail at the session dependency before touching the DB.

**Alternatives considered**: None — this follows the established pattern by construction.

## D10: Database migration

**Decision**: None required.

**Rationale**: The feature mutates existing rows' existing `is_read` column. Constitution gate 3 (Alembic migrations) applies only to schema changes; there is none. No enum extension, no new table, no new index (the `ix_notifications_recipient_unread` composite index from migration `0006` already serves the new query).
