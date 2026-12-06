# Feature Specification: Ticket Kanban Board

**Feature Branch**: `009-ticket-kanban-board`

**Created**: 2026-11-07

**Status**: Draft

**Input**: User description: "Add a Kanban board view for tickets, where Support Team members and ticket-creating Members can see and manage their own tickets visually, with drag-and-drop status updates. Support Team members see a board of tickets assigned to them with drag-and-drop between actionable status columns; ticket-creating Members see a read-only board of tickets they raised across the full status journey. Depends on 003 (status state machine), 005 (status-change notifications), 007 (design system/routing), 008 (comment/Q&A indicator)."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Support Member Manages Assigned Tickets Visually (Priority: P1)

A Support Team member opens the ticket board and sees only the tickets assigned to them, arranged in columns representing their actionable statuses: Open, In Progress, On Hold, and Done. The member drags a ticket card from one column to another (for example, from In Progress to On Hold) to change the ticket's status. The card moves immediately, a confirmation confirms the change, and the change persists: it survives a page refresh, appears in the ticket's history exactly as a manually-triggered status change would, and the ticket creator receives the same notification they would receive for a manual status change.

**Why this priority**: This is the core value of the feature — giving Support members a fast, visual way to advance their own work. Without drag-and-drop status management there is no board worth shipping.

**Independent Test**: Log in as a Support member with at least one assigned ticket, drag the card between two columns, refresh the page, and verify the ticket's new status, history entry, and creator notification. Fully testable with two user accounts and no other feature work.

**Acceptance Scenarios**:

1. **Given** a Support member with assigned tickets in several actionable statuses, **When** they open the board, **Then** they see only their assigned tickets grouped into Open, In Progress, On Hold, and Done columns, and no ticket in Pending Approval or Rejected status appears anywhere on the board.
2. **Given** a ticket card in the In Progress column, **When** the member drags it to the On Hold column, **Then** the card appears in On Hold immediately, a confirmation message is shown, the ticket's status is changed via the same status-change action used elsewhere in the product, and the change persists after a page refresh.
3. **Given** a successfully drag-completed status change, **When** anyone views the ticket's history, **Then** the change is recorded with the Support member as the actor and is noted as having been made via the board, and **When** the ticket creator checks their notifications, **Then** they have received the same status-change notification a manual change would produce.
4. **Given** a ticket whose current status permits only some next statuses, **When** the member drags its card toward a column that is not a valid transition, **Then** that target column is visually indicated as not allowed for this card (disabled/rejected affordance) and dropping there causes no change — the card reverts to (or remains in) its original column.
5. **Given** a drag that ultimately fails server-side (for example, a permission error, an invalid transition, or a network failure), **When** the drop completes, **Then** the card returns to its original column and an error message explains why the change did not happen.
6. **Given** a ticket that cannot be moved to Done due to an existing business rule from the ticket lifecycle, **When** the member drops it on the Done column anyway, **Then** the change is refused by the same rules that govern manual status changes, the card reverts, and the member sees an explanatory message. The board never bypasses a business rule.

---

### User Story 2 - Ticket Creator Tracks Their Tickets' Full Journey (Priority: P2)

A Member (ticket creator) opens the board and sees a read-only visual of every ticket they raised, grouped across all statuses — including Pending Approval and Rejected, which do not appear on the Support board — so they can follow each ticket's complete journey from creation to completion. Cards can be clicked to open the ticket detail view, but no card can be dragged and no status can be changed from this board.

**Why this priority**: Delivers real visibility value to ticket creators, but is a viewing surface rather than a management surface; the Support workflow (Story 1) is the primary reason the board exists.

**Independent Test**: Log in as a Member who has raised tickets in multiple statuses (including pending-approval and rejected), open the board, verify all own tickets appear grouped by status, click a card to reach the ticket detail page, and verify no drag interaction changes any status.

**Acceptance Scenarios**:

1. **Given** a Member with raised tickets in every status, **When** they open the board, **Then** they see all of their own raised tickets grouped into columns covering the full status set, including Pending Approval and Rejected, and no ticket raised by anyone else appears.
2. **Given** a card on the Member's board, **When** the member attempts to drag it, **Then** nothing happens — drag-and-drop is not available and no status change can be initiated from this board.
3. **Given** a card on the Member's board, **When** the member clicks it, **Then** they are taken to that ticket's detail view.
4. **Given** a Member's own ticket in Pending Approval, **When** a reviewer approves or rejects it, **Then** the ticket moves to the appropriate column the next time the member loads or refreshes the board.

---

### User Story 3 - Board Is Usable and Consistent with the Product (Priority: P3)

The board behaves like a first-class page of the product: it lives at its own URL reachable from the ticket navigation (refresh-safe and shareable), each column header shows how many tickets it holds, the board scrolls horizontally on narrow screens so the left-to-right status flow is preserved (columns never stack vertically), cards present consistent information at a glance, keyboard users can perform the same status changes as mouse users, and empty columns show a clear empty state instead of a blank gap.

**Why this priority**: These qualities make the board trustworthy and accessible, but the board still delivers its core value without them; they polish and harden Stories 1 and 2.

**Independent Test**: Open the board at its URL, refresh the browser to confirm the same view reloads, resize/narrow the viewport to confirm horizontal scrolling, inspect a column header for its count, tab through the board to verify keyboard-operable status changes, and confirm empty columns render an identifiable empty state.

**Acceptance Scenarios**:

1. **Given** any user entitled to the board, **When** they refresh the browser on the board URL or share the URL with an equally-entitled colleague, **Then** the same board view loads — the view's identity lives in the URL, not in transient client state.
2. **Given** a board with tickets in a column, **When** the user looks at the column header, **Then** the number of tickets in that column is displayed and matches the cards shown.
3. **Given** a narrow viewport, **When** the board renders, **Then** columns keep their left-to-right order and the board scrolls horizontally; columns do not stack vertically.
4. **Given** a keyboard-only user on the Support board, **When** they focus a card and use the keyboard interaction to pick it up and move it to another column, **Then** the same status change, validation, and revert-on-failure behavior occurs as with pointer dragging.
5. **Given** a column with no tickets, **When** the board renders, **Then** the column shows a clear empty state rather than an empty gap.
6. **Given** any card on either board, **When** the user views it, **Then** it shows the ticket identifier, title, a color-coded priority badge consistent with the existing design system, the assignee (on the Support board) or the creator (on the Member board), and — when the ticket has an outstanding unanswered question — a visible indicator to that effect.

---

### Edge Cases

- What happens when the board data is stale — the ticket's status was changed elsewhere (another tab, another user, the detail view) while the member was viewing the board? The drop attempt must fail cleanly, the card must revert to its original column, and the member must see an explanatory message; reloading the board reflects the true current state.
- What happens when the ticket the member is dragging was reassigned to someone else mid-drag? The change must be refused by the same permission rules as a manual change, the card must revert, and an explanatory message must appear.
- What happens when the member drops a card back into the column it came from? This must be a no-op: no API call, no history entry, no notification.
- What happens when the Support member has no assigned tickets at all? The board renders with all columns present and their empty states shown.
- What happens when the network connection drops between picking up a card and the server confirming the change? The optimistic placement must be undone (card reverts) and an error message explains the change did not happen.
- What happens when a ticket is in a non-actionable state (Pending Approval / Rejected) from the Support member's perspective? It does not appear on the Support board at all — there is no column for it and no way to interact with it there.
- What happens when a Support member has tickets in "Done"? Done tickets appear in the Done column as completed work; the board does not auto-hide them in v1 (no automatic archival/culling).

## Requirements *(mandatory)*

### Functional Requirements

**Board availability and scoping**

- **FR-001**: The system MUST provide the ticket board as a primary view at its own URL route, reachable from the main ticket navigation, refresh-safe and deep-linkable per the routed-pages principle.
- **FR-002**: The system MUST show a Support Team member only tickets assigned to them on their board, grouped into columns for Open, In Progress, On Hold, and Done.
- **FR-003**: The system MUST NOT display tickets in Pending Approval or Rejected status anywhere on the Support board.
- **FR-004**: The system MUST show a Member (ticket creator) a read-only board of only the tickets they raised, grouped into columns covering the full status set, including Pending Approval and Rejected.
- **FR-005**: The system MUST NOT offer drag-and-drop status changes on the Member (creator) board.
- **FR-006**: The system MUST NOT expose the board to Team Leaders or Super Admins in v1 (no navigation entry and no board access); an oversight board for these roles is explicitly deferred.
- **FR-007**: The system MUST NOT allow a Support member to see or move tickets assigned to other members via the board.

**Drag-and-drop status changes (Support board only)**

- **FR-008**: Dragging a card to another column MUST trigger the same underlying status-change action and validation used by the existing manual status-change control — no separate or parallel permission path may exist.
- **FR-009**: Only status transitions valid under the existing ticket state machine MUST be accepted; the system MUST visually indicate which target columns are not allowed for a given card while it is being dragged, and MUST refuse a drop on a disallowed target without changing any state.
- **FR-010**: On a valid drop, the system MUST optimistically place the card in the target column, then persist the change; on success the card remains and a confirmation message is shown; on failure the card MUST revert to its original column and an error message MUST explain why.
- **FR-011**: Every drag-triggered status change MUST be recorded in the ticket's audit history exactly as a manually-triggered change would be, with the performing Support member as the actor and a note that the change was made via the board.
- **FR-012**: Every drag-triggered status change MUST trigger the same notification flow as a manual status change, so the ticket creator is notified identically regardless of how the change was made.
- **FR-013**: A drop back into the card's original column MUST be a no-op (no state change, no history entry, no notification).
- **FR-014**: The board MUST be an alternative input method for the same action — it MUST NOT bypass any existing business rule, precondition, or permission that governs manual status changes; every refused change MUST revert the card and surface an explanation.

**Card content and board usability**

- **FR-015**: Each card MUST display the ticket identifier, its title/short description, a color-coded priority badge consistent with the existing design system, the assignee's name (Support board) or creator's name (Member board), and — when the ticket has an outstanding unanswered question — a visible unanswered-question indicator.
- **FR-016**: Cards on both boards MUST use the established visual design system; no new ad-hoc styling may be introduced for cards, badges, or columns.
- **FR-017**: Column headers MUST display the count of tickets currently shown in the column.
- **FR-018**: The board layout MUST preserve the left-to-right status-flow metaphor on narrow screens by scrolling horizontally; columns MUST NOT stack vertically.
- **FR-019**: Drag-and-drop status changes MUST be fully operable by keyboard alone, with the same validation and revert-on-failure behavior as pointer dragging.
- **FR-020**: Empty columns MUST display a clear empty state.
- **FR-021**: Clicking a card MUST navigate to that ticket's detail view (applicable to both boards).
- **FR-022**: The board MUST reflect current server state on load and on manual refresh; real-time multi-user synchronization (live updates while the board is open) is explicitly out of scope for v1.

### Key Entities *(include if feature involves data)*

- **Ticket** (existing): the work item displayed as a card. Relevant attributes for this feature: identifier, title/short description, status (per the existing state machine), priority, assignee, creator, and outstanding unanswered-question state (computed from the existing comment/Q&A data, never stored on the ticket).
- **Ticket Status** (existing): governed by the existing state machine and its transition table; the board's Support columns correspond to the actionable statuses, and the Member board's columns cover the full status set. The board introduces no new statuses and no new transition rules.
- **Ticket History** (existing): the immutable audit record; drag-triggered changes append entries here indistinguishable in structure from manual changes, with a method note that the change was made via the board.
- **Notification** (existing): status-change notifications generated for the ticket creator; the board reuses this flow unchanged.
- **Board View** (new, presentation-only): a user-specific visual arrangement of tickets into status columns. It holds no persisted state of its own — no board layout, column order, or card position is stored; the board is always a projection of current ticket data.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A Support Team member can change an assigned ticket's status by dragging its card (for example, In Progress to On Hold) and the change persists after a page refresh in 100% of valid attempts.
- **SC-002**: 100% of invalid drag targets (transitions disallowed by the existing state machine, or drops that fail permission/business-rule checks) are either prevented before the drop or cleanly reverted after it, with an explanation shown to the member — zero invalid status changes ever persist via the board.
- **SC-003**: Every drag-triggered status change is verifiable in the ticket's audit history with the correct actor and a board-method note, and produces a notification to the ticket creator identical to a manual change, in 100% of successful drags.
- **SC-004**: A ticket-creating Member can see the full status journey of every ticket they raised on a single board view, and can perform zero status modifications from it.
- **SC-005**: A Support member can locate and move a ticket on the board in under 10 seconds for a board with up to 100 assigned tickets, and the board renders within 2 seconds of navigation at that volume.
- **SC-006**: Keyboard-only users can complete the same status-change task as mouse users with no difference in outcome.

## Assumptions

- **Technology choice (user-mandated)**: drag-and-drop is implemented with dnd-kit (`@dnd-kit/core` + `@dnd-kit/sortable`), chosen for active maintenance, built-in accessibility (keyboard dragging, screen-reader support), smooth animations, and strong TypeScript support — explicitly avoiding the deprecated react-beautiful-dnd. Requirements above are written behavior-first so the spec remains implementation-agnostic; this library choice is binding input to `/speckit-plan`, not part of the behavioral contract.
- The board reuses the existing ticket retrieval, status-change, audit-history, and notification capabilities; no new backend business rules are introduced by this feature. Any new or extended read endpoint needed to fetch board-scoped tickets (assigned-to-me / raised-by-me with the unanswered-question indicator) is a contract surface change, not a rule change.
- The unanswered-question indicator reuses the existing computed awaiting-response semantics from the comment/Q&A feature (respondent = creator, or assignee when the creator asked; cleared only by the respondent's later comment); it is computed, never stored.
- "Done" tickets remain visible on the Support board indefinitely in v1 (no auto-archival); if board clutter becomes a problem, culling can be added later.
- Board data refreshes on page load and manual refresh only; multi-user live sync (websockets/polling-based live updates) is deferred.
- Team Leader / Super Admin board access is deferred to a possible future read-only oversight board; this spec makes no provision for it.
