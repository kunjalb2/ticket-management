# Feature Specification: Mark All Notifications Read

**Feature Branch**: `012-mark-all-notifications-read`

**Created**: 2026-12-06

**Status**: Draft

**Input**: User description: "we have http://localhost:5173/notifications page where we display notification and count. We might have more notifications so it's not good to read all one by one. So, make one button 'Mark all read' so it will read all notifications. Button should be disabled when there is no notification or unread notification count is 0."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Bulk-mark all notifications as read (Priority: P1)

A user returns to the notifications page after being away and finds a long list of unread notifications. Instead of clicking each notification's mark-as-read action one at a time, the user activates a single "Mark all read" control, and every one of their unread notifications becomes read in one step. The unread count shown on the page (and anywhere the unread count is surfaced, such as the header bell) drops to zero immediately after the action completes.

**Why this priority**: This is the entire point of the feature — a user with many unread notifications currently has no efficient way to clear them. Without this story the feature does not exist.

**Independent Test**: Can be fully tested by signing in as a user with several unread notifications, using the "Mark all read" action once, and verifying all notifications show as read and the unread count is zero.

**Acceptance Scenarios**:

1. **Given** a user with multiple unread notifications, **When** the user activates "Mark all read", **Then** all of that user's unread notifications become read and the unread count becomes 0.
2. **Given** a user with a mix of read and unread notifications, **When** the user activates "Mark all read", **Then** every unread notification becomes read, previously read notifications remain read and unchanged, and the unread count becomes 0.
3. **Given** a user who just used "Mark all read", **When** the user leaves and later returns to the notifications page, **Then** all notifications still show as read and the unread count remains 0 (the effect is persistent, not visual-only).
4. **Given** a user with zero unread notifications but some previously read notifications, **When** the user views the notifications page, **Then** the "Mark all read" control is visible but disabled.

---

### User Story 2 - Control availability reflects notification state (Priority: P2)

The "Mark all read" control must never invite an action that cannot do anything. When the user has no notifications at all, or has notifications but none unread, the control is disabled so the user understands there is nothing to mark. When at least one unread notification exists, the control is enabled and clearly discoverable on the notifications page.

**Why this priority**: This governs the usability and honesty of the control introduced in User Story 1, but it is a refinement of presentation and state handling rather than the core capability.

**Independent Test**: Can be fully tested by observing the notifications page in three states — no notifications, only read notifications, and at least one unread notification — and verifying the control is disabled, disabled, and enabled respectively.

**Acceptance Scenarios**:

1. **Given** a user with no notifications at all, **When** the user views the notifications page, **Then** the "Mark all read" control is visible but disabled.
2. **Given** a user with only read notifications, **When** the user views the notifications page, **Then** the "Mark all read" control is disabled.
3. **Given** a user with at least one unread notification, **When** the user views the notifications page, **Then** the "Mark all read" control is enabled.
4. **Given** the "Mark all read" action has just completed successfully, **When** the page state updates, **Then** the control becomes disabled (unread count is now 0).

---

### User Story 3 - Strictly personal scope (Priority: P3)

Marking all notifications read affects only the acting user's own notifications. No other user's notifications — including notifications that reference shared tickets or shared events — are touched by the action.

**Why this priority**: It is a safety/scope guarantee that protects other users' data, but it inherits directly from the existing notification ownership model and is unlikely to behave otherwise if User Story 1 is implemented correctly.

**Independent Test**: Can be fully tested by signing in as two users who each have unread notifications, using "Mark all read" as one of them, and verifying the other user's notifications and unread count are untouched.

**Acceptance Scenarios**:

1. **Given** two users who each have unread notifications, **When** user A activates "Mark all read", **Then** only user A's notifications become read and user B's unread count is unchanged.
2. **Given** a signed-out visitor (no session), **When** a request to mark all notifications read is attempted, **Then** the request is rejected and no notification state changes.

### Edge Cases

- What happens when the user activates "Mark all read" twice in quick succession? The second activation must be prevented or harmless: after the first completes there is nothing left to mark, and the control becomes disabled.
- What happens when the mark-all action fails (e.g., connection loss mid-request)? The user's notifications must remain in their prior state, the unread count must not silently show 0 when unread items remain, and the user should be able to retry.
- What happens when new notifications arrive between loading the page and activating "Mark all read"? All of the user's unread notifications — including the newly arrived ones — end up read after the action.
- What happens when the user has a very large number of unread notifications? The action completes in a single step without the user needing to paginate through or interact with each page of the list.
- What happens when the user marks all read on one device/browser tab while another tab is open? The other tab's stale view must not resurrect unread counts as truth; the next data refresh reflects the persisted read state.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The notifications page MUST provide a single "Mark all read" action that marks every unread notification belonging to the signed-in user as read in one step.
- **FR-002**: The "Mark all read" action MUST be scoped strictly to the acting user's own notifications; it MUST NOT affect any other user's notifications.
- **FR-003**: The "Mark all read" control MUST be disabled when the user has no notifications at all.
- **FR-004**: The "Mark all read" control MUST be disabled when the user's unread notification count is 0 (including after a successful mark-all action).
- **FR-005**: The "Mark all read" control MUST be enabled whenever the user has at least one unread notification.
- **FR-006**: After a successful "Mark all read" action, the unread count displayed on the notifications page and the unread count surfaced elsewhere in the application (e.g., the header notification indicator) MUST both reflect 0 without requiring a full page reload.
- **FR-007**: After a successful "Mark all read" action, the read state MUST persist: returning to the notifications page later (including via refresh or a shared URL) MUST show all notifications as read.
- **FR-008**: The "Mark all read" action MUST be idempotent in effect — activating it when there is nothing unread changes no state and reports success (or is prevented by FR-004's disabled state).
- **FR-009**: If the "Mark all read" action fails, the user's notification state MUST remain unchanged, the displayed unread count MUST remain accurate (not optimistically zeroed on failure), and the user MUST be informed of the failure in a non-blocking way with the ability to retry.
- **FR-010**: A user who is not signed in MUST NOT be able to mark any notifications read; the action requires an authenticated session.
- **FR-011**: The read state set by "Mark all read" MUST be indistinguishable from read state set by marking notifications individually (same meaning, same persistence, same downstream effects such as the unread count).

### Key Entities *(include if feature involves data)*

- **Notification**: A per-user message about a ticket-related event. Key attributes for this feature: which user it belongs to, whether it has been read, and when it was read. The feature changes only the read flag and read timestamp of the acting user's notifications — no other notification attribute is modified.
- **Unread notification count**: The number of the signed-in user's notifications that are not yet read. It drives the enabled/disabled state of the "Mark all read" control and is displayed on the notifications page and in the application header.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A user with any number of unread notifications (verified up to at least 100) can clear all of them with a single action, completing in under 3 seconds under normal conditions.
- **SC-002**: After the mark-all action, the displayed unread count is 0 in 100% of successful cases, on the notifications page and in the header indicator, without a full page reload.
- **SC-003**: The "Mark all read" control is disabled in 100% of cases where the user has no notifications or zero unread notifications, and enabled in 100% of cases where at least one unread notification exists.
- **SC-004**: A failed mark-all attempt leaves every notification in its prior state with an accurate unread count (0 discrepancies observed in testing).
- **SC-005**: Marking all read reduces the per-notification effort from N individual actions to exactly 1 action, for any N ≥ 1.

## Assumptions

- The action is offered on the existing notifications page; the page's current layout (list of notifications plus unread count) is otherwise unchanged.
- "Mark all read" applies to all of the user's notifications across all pages of the list, not just the notifications currently visible on one page.
- Only the acting user's read flags change; no audit-history entries, notifications to other users, or ticket state changes result from this action.
- The existing per-notification mark-as-read behavior remains available and unchanged; "Mark all read" is an addition, not a replacement.
- Error feedback follows the application's existing non-blocking notification pattern (toast-style message) with a retry via re-activating the control.
- No confirmation dialog is needed: marking notifications read is a low-risk, effectively reversible-by-nothing-but-harmless action (read state only affects the user's own unread count and unread highlighting).

## Dependencies

- The existing notifications feature: the per-user notification list, per-item mark-as-read behavior, and the unread notification count (including the header indicator) that this feature extends.
- The existing authenticated-session mechanism that identifies which user's notifications are in scope.
