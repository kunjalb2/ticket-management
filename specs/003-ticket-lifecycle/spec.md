# Feature Specification: Ticket Lifecycle

**Feature Branch**: `003-ticket-lifecycle`

**Created**: 2026-10-30

**Status**: Draft

**Input**: User description: "Build the core Ticket Lifecycle for the Ticket Management System (depends on 001-user-team-management, 002-issue-category-management). Ticket creation with Issue Category, Description, Priority (Low/Medium/High/Critical); OPEN initial status; immutable history/audit log; approval workflow (PENDING_APPROVAL → approve/reject by Team Leader); manual assignment to support members; reassignment by Super Admin/Support Team Leader; status state machine (OPEN, PENDING_APPROVAL, IN_PROGRESS, ON_HOLD, DONE, REJECTED) with validated transitions and history recording."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Team Member raises a ticket (Priority: P1)

A signed-in Team Member raises a ticket by choosing an active Issue Category,
writing a description, and picking a priority (Low, Medium, High, or
Critical). The system checks the category's "Needs Approval" flag: if the
flag is false, the ticket is created with status OPEN and is immediately
visible in the ticket list; if the flag is true, the ticket is created with
status PENDING_APPROVAL and waits for a Team Leader's decision (Story 2). In
both cases the system records who created the ticket, when it was created,
and writes the first entry into the ticket's history log.

**Why this priority**: Ticket creation is the entry point to the entire
lifecycle — without it there are no tickets to approve, assign, or track.

**Independent Test**: Can be fully tested by signing in as a Team Member,
creating one ticket in a "Needs Approval = false" category and one in a
"Needs Approval = true" category, and verifying each ticket's status,
creator, and creation timestamp — plus a history entry for each.

**Acceptance Scenarios**:

1. **Given** a signed-in Team Member and an active category with "Needs
   Approval" false, **When** they submit a ticket with a description and
   priority "High", **Then** the ticket is created with status OPEN, the
   creator and creation timestamp are recorded, and a history entry records
   the ticket's creation.
2. **Given** a signed-in Team Member and an active category with "Needs
   Approval" true, **When** they submit a ticket, **Then** the ticket is
   created with status PENDING_APPROVAL and a history entry records the
   creation and the pending-approval state.
3. **Given** a signed-in Team Member, **When** they submit a ticket without
   a category, description, or priority, **Then** the system rejects the
   submission and explains which required field is missing.
4. **Given** a signed-in Team Member, **When** they submit a ticket against
   a deactivated category, **Then** the system rejects the submission and
   explains the category is not available for new tickets.
5. **Given** a user who is not a Team Member, Team Leader, or Super Admin
   (unauthenticated visitor), **When** they attempt to raise a ticket,
   **Then** the system denies the action.
6. **Given** a Team Leader submits a ticket in an approval-needed category,
   **When** the ticket is created, **Then** it enters PENDING_APPROVAL like
   any other ticket (leaders are not exempt from approval on their own
   tickets).

---

### User Story 2 - Team Leader approves or rejects pending tickets (Priority: P1)

The designated approver — the Team Leader responsible for tickets in a
given approval-needed category (by default, the configurable Support Team
Leader) — opens the queue of PENDING_APPROVAL tickets they are responsible
for and reviews each one. They can Approve, which moves the ticket to OPEN
and makes it ready for Support assignment (Story 3), or Reject with an
optional reason, which moves the ticket to REJECTED. Rejected tickets are
terminal: the creator can still see the ticket and the rejection reason,
but no further work can happen on it. Every approval and rejection is
recorded in the ticket's history with the deciding actor and timestamp.

**Why this priority**: Approval gating is a defining business rule of this
system — without the approve/reject step, tickets in approval-needed
categories would be stuck in PENDING_APPROVAL forever.

**Independent Test**: Can be fully tested by creating a ticket in an
approval-needed category, signing in as the designated approver, approving
one ticket and rejecting another with a reason, and verifying each ticket's
resulting status, the reason's visibility to the creator, and the history
entries.

**Acceptance Scenarios**:

1. **Given** a ticket in PENDING_APPROVAL, **When** the designated approver
   approves it, **Then** the ticket's status becomes OPEN and the history
   records the approval with actor and timestamp.
2. **Given** a ticket in PENDING_APPROVAL, **When** the designated approver
   rejects it with the reason "Duplicate of an existing request", **Then**
   the ticket's status becomes REJECTED and the creator can see the ticket
   with that reason.
3. **Given** a ticket in PENDING_APPROVAL, **When** the designated approver
   rejects it without a reason, **Then** the rejection still succeeds and
   the ticket becomes REJECTED.
4. **Given** a ticket in REJECTED status, **When** anyone attempts any
   further action on it (approve, assign, or status change), **Then** the
   system denies the action and explains REJECTED is a terminal state.
5. **Given** a ticket in PENDING_APPROVAL, **When** a Team Leader who is
   NOT the designated approver attempts to approve or reject it, **Then**
   the system denies the action.
6. **Given** a ticket in PENDING_APPROVAL, **When** its creator attempts to
   approve or reject it, **Then** the system denies the action.

---

### User Story 3 - Tickets are manually assigned and reassigned (Priority: P1)

A ticket that is OPEN and unassigned (because its category needed no
approval, or because it was just approved) can be assigned by a Super Admin
or the Support Team Leader to a member of the Support Team. Assignment is a
deliberate manual choice in this specification — the person assigning sees
the ticket's category, description, and priority, and picks a Support Team
member. Later, a Super Admin or the Support Team Leader can reassign the
ticket to a different Support Team member at any time; each assignment or
reassignment is recorded in the ticket's history with who did it, when, and
from whom to whom.

**Why this priority**: A ticket nobody owns never gets worked on —
assignment is what turns an OPEN ticket into someone's responsibility. The
manual step is also the seam where the future AI-based selection feature
(a separate specification) will plug in.

**Independent Test**: Can be fully tested by creating a ticket in a
no-approval category, assigning it to a Support Team member, reassigning it
to a different member, and verifying the assignee changes and both actions
appear in the history log.

**Acceptance Scenarios**:

1. **Given** an OPEN unassigned ticket, **When** a Super Admin assigns it
   to a Support Team member, **Then** the ticket shows that member as its
   assignee and the history records the assignment.
2. **Given** an assigned ticket, **When** the Support Team Leader
   reassigns it to a different Support Team member, **Then** the assignee
   changes and the history records the reassignment with the previous and
   new assignee, the actor, and the timestamp.
3. **Given** an OPEN unassigned ticket, **When** a Support Team member or
   plain Team Member attempts to assign it, **Then** the system denies the
   action.
4. **Given** an assignment attempt naming a user who is not an active
   Support Team member, **When** a Super Admin submits it, **Then** the
   system rejects the assignment and explains the target must be an active
   Support Team member.
5. **Given** an assigned ticket in PENDING_APPROVAL or REJECTED status,
   **When** a Super Admin attempts to assign it, **Then** the system denies
   the action and explains the ticket must be in a workable state
   (assignment applies to OPEN tickets and to reassignment of
   already-assigned workable tickets).

---

### User Story 4 - Assigned member works the ticket through a validated status machine (Priority: P1)

The Support Team member a ticket is assigned to moves it through its
working statuses: they start work (OPEN → IN_PROGRESS), can pause it
(IN_PROGRESS → ON_HOLD) and resume (ON_HOLD → IN_PROGRESS), and finish it
(IN_PROGRESS or ON_HOLD → DONE). Only the assigned member can make these
transitions (a Super Admin may act on any ticket). The system validates
every transition against an explicit state machine — an illegal transition
such as OPEN → DONE or DONE → IN_PROGRESS is refused with a clear message.
Every legal transition is recorded in the ticket's history with the actor,
timestamp, previous status, and new status.

**Why this priority**: The working status machine is how everyone answers
"where is this ticket?" — it is the core tracking behavior the whole system
exists to provide.

**Independent Test**: Can be fully tested by assigning a ticket, walking it
through OPEN → IN_PROGRESS → ON_HOLD → IN_PROGRESS → DONE, verifying each
step's status and history entry, then attempting the illegal transition
DONE → IN_PROGRESS and verifying it is refused.

**Acceptance Scenarios**:

1. **Given** an OPEN ticket assigned to a Support Team member, **When** the
   assigned member moves it to IN_PROGRESS, **Then** the status becomes
   IN_PROGRESS and the history records the transition.
2. **Given** a ticket in IN_PROGRESS, **When** the assigned member moves it
   to ON_HOLD, **Then** the status becomes ON_HOLD; when they later move it
   back to IN_PROGRESS, **Then** the status becomes IN_PROGRESS again.
3. **Given** a ticket in IN_PROGRESS, **When** the assigned member moves it
   to DONE, **Then** the status becomes DONE.
4. **Given** a ticket in ON_HOLD, **When** the assigned member moves it to
   DONE, **Then** the status becomes DONE.
5. **Given** a ticket in OPEN, **When** anyone attempts to move it directly
   to DONE or ON_HOLD, **Then** the system refuses the transition and
   explains the only legal next status is IN_PROGRESS.
6. **Given** a ticket in DONE, **When** anyone attempts any further status
   change, **Then** the system refuses and explains DONE is a terminal
   status.
7. **Given** a ticket assigned to Support Team member A, **When** Support
   Team member B attempts a status change on it, **Then** the system denies
   the action and explains only the assigned member (or a Super Admin) may
   change the status.

---

### User Story 5 - Anyone involved can view a ticket's immutable history (Priority: P2)

For every ticket, the people who can see the ticket can also view its full
history: an ordered, timestamped log of every recorded event — creation,
approval or rejection (with reason), assignment, reassignment, and each
status transition — each entry showing what happened, who did it, and when.
History entries can never be edited or deleted by anyone, including the
Super Admin; the log only ever grows by appending.

**Why this priority**: The audit trail is the accountability backbone and
the success criteria demand "full history visible at every step", but each
individual story above already writes history — viewing it is a read-side
capability layered on top.

**Independent Test**: Can be fully tested by taking one ticket through
creation, assignment, and two status transitions, then reading its history
and verifying all four events appear in order with actor and timestamp, and
verifying no interface offers any way to alter existing entries.

**Acceptance Scenarios**:

1. **Given** a ticket that has been created, assigned, and moved through
   two status changes, **When** its history is viewed, **Then** at least
   four entries appear in chronological order, each with the event type,
   actor, and timestamp (and from/to statuses for transitions).
2. **Given** a rejection with reason recorded in a ticket's history,
   **When** the ticket's creator views the history, **Then** the rejection
   entry and its reason are visible.
3. **Given** any existing history entry, **When** any user — including a
   Super Admin — attempts to modify or remove it, **Then** no such action
   exists in the system; the entry remains unchanged.

---

### Edge Cases

- What happens when a ticket's category is deactivated after the ticket is
  created? The ticket keeps its full lifecycle behavior (approval, status
  changes, history) — category deactivation only blocks new ticket
  creation.
- What happens when the assigned Support Team member is deactivated or
  moved off the Support Team while a ticket is assigned to them? The ticket
  keeps its status but is flagged as having an inactive assignee so a Super
  Admin or the Support Team Leader can reassign it; the deactivated member
  can no longer make transitions.
- What happens when two people attempt conflicting actions at the same
  moment (e.g., simultaneous approval and reassignment)? The system applies
  exactly one action and refuses the other with a clear message — no
  duplicate or partial history entries.
- What happens when a Team Leader who leads multiple responsibilities is
  the designated approver and also the ticket's creator? The creator can
  never approve their own ticket (see Story 2, scenario 6); another
  designated approver must decide.
- What happens when a ticket is reassigned while IN_PROGRESS or ON_HOLD?
  Reassignment is allowed and recorded; the new assignee continues from the
  current status.
- What happens when history grows large? The history is served in
  chronological order and remains fully readable regardless of entry count.

## Requirements *(mandatory)*

### Functional Requirements

**Ticket creation**

- **FR-001**: System MUST allow any Team Member (and, without loss of
  generality, Team Leaders and Super Admins acting as requesters) to create
  a ticket supplying exactly: an active Issue Category, a non-empty
  Description, and a Priority of Low, Medium, High, or Critical.
- **FR-002**: System MUST reject ticket creation when any required field is
  missing, the category is deactivated, or the priority is outside the
  four allowed values.
- **FR-003**: System MUST set the initial ticket status from the category's
  "Needs Approval" flag at creation time: PENDING_APPROVAL when true, OPEN
  when false.
- **FR-004**: System MUST record the ticket's creator and creation
  timestamp on the ticket and MUST write a creation entry to the ticket's
  history at creation.

**Approval workflow**

- **FR-005**: System MUST route tickets in PENDING_APPROVAL to a designated
  approver: the Team Leader of the team tied to the ticket's category when
  such a tie exists, otherwise the configurable Support Team Leader.
- **FR-006**: System MUST allow the designated approver to Approve a
  PENDING_APPROVAL ticket, which MUST move it to OPEN.
- **FR-007**: System MUST allow the designated approver to Reject a
  PENDING_APPROVAL ticket with an optional reason, which MUST move it to
  REJECTED.
- **FR-008**: System MUST deny approve/reject actions to anyone who is not
  the designated approver, including the ticket's own creator.
  - *2026-11 amendment (approve-reject-permission-model)*: the Super Admin is
    a **full override** for the approve/reject action and MUST be able to
    approve or reject ANY ticket regardless of team or category — including
    when no designated approver is configured. The Support Team Leader's
    designated-approver scope (any ticket, any raising team) is unchanged, as
    is the rule that any other Team Leader may decide only tickets raised by
    members of their own team. The creator-cannot-decide-own-ticket rule
    remains absolute for all roles (the Super Admin never raises tickets).
- **FR-009**: System MUST keep REJECTED tickets visible to their creator
  together with the rejection reason, and MUST treat REJECTED as terminal
  (no further lifecycle actions permitted).
- **FR-010**: System MUST record every approval and rejection in the
  ticket's history with the deciding actor, timestamp, decision, and any
  reason given.

**Assignment & reassignment**

- **FR-011**: System MUST allow a Super Admin or the Support Team Leader to
  assign an OPEN unassigned ticket to an active Support Team member.
- **FR-012**: System MUST allow a Super Admin or the Support Team Leader to
  reassign an already-assigned ticket to another active Support Team member
  at any time when the ticket is in a workable status (OPEN, IN_PROGRESS,
  ON_HOLD).
- **FR-013**: System MUST reject assignment or reassignment attempts that
  name a user who is not an active Support Team member, and attempts to
  assign a ticket that is PENDING_APPROVAL, REJECTED, or DONE.
- **FR-014**: System MUST deny assignment and reassignment to users other
  than Super Admins and the Support Team Leader.
- **FR-015**: System MUST record every assignment and reassignment in the
  ticket's history with the actor, timestamp, and previous and new
  assignees.
- **FR-016**: The assignment step MUST be a single, self-contained
  operation so that a future automated (AI-based) selection capability can
  replace or assist the manual selection without changing the surrounding
  workflow, and any automated recommendation MUST remain advisory pending
  human confirmation.

**Status management**

- **FR-017**: System MUST restrict ticket statuses to exactly: OPEN,
  PENDING_APPROVAL, IN_PROGRESS, ON_HOLD, DONE, REJECTED.
- **FR-018**: System MUST validate every status change against an explicit
  state machine permitting only these transitions: PENDING_APPROVAL → OPEN
  (approval), PENDING_APPROVAL → REJECTED (rejection), OPEN → IN_PROGRESS,
  IN_PROGRESS → ON_HOLD, ON_HOLD → IN_PROGRESS, IN_PROGRESS → DONE,
  ON_HOLD → DONE. All other transitions MUST be refused with an
  explanation of the legal transitions from the current status.
- **FR-019**: System MUST allow the assigned Support Team member to perform
  the working transitions (OPEN → IN_PROGRESS, IN_PROGRESS ↔ ON_HOLD, and
  IN_PROGRESS/ON_HOLD → DONE); a Super Admin MAY perform any legal
  transition on any ticket; no one else may change status.
- **FR-020**: System MUST treat DONE and REJECTED as terminal statuses
  (source of no further transitions).
- **FR-021**: System MUST record every status transition in the ticket's
  history with the actor, timestamp, previous status, and new status.

**History / audit log**

- **FR-022**: System MUST maintain a per-ticket history in which entries
  are append-only: no action available to any user, including the Super
  Admin, may edit or delete an existing entry.
- **FR-023**: System MUST make each history entry show the event type,
  the acting user, the timestamp, and the details relevant to the event
  type (e.g., reason for rejection, previous/new assignee for
  reassignment, previous/new status for transitions).
- **FR-024**: System MUST present a ticket's history in chronological
  order to every user who can see that ticket.

**Visibility**

- **FR-025**: System MUST let the ticket's creator see their ticket in all
  statuses, including PENDING_APPROVAL (with the fact it awaits approval)
  and REJECTED (with the reason).
- **FR-026**: System MUST let the designated approver see the queue of
  PENDING_APPROVAL tickets awaiting their decision, and let Super Admins
  see all tickets.

### Key Entities *(include if feature involves data)*

- **Ticket**: A unit of work raised by a Team Member. Attributes: category
  (reference to an Issue Category, kept even if that category is later
  deactivated), description, priority (Low/Medium/High/Critical), current
  status (OPEN, PENDING_APPROVAL, IN_PROGRESS, ON_HOLD, DONE, REJECTED),
  creator, creation timestamp, current assignee (a Support Team member, or
  none), rejection reason (when rejected). A ticket references exactly one
  category and at most one assignee; its history is exactly one ordered
  set of history entries.
- **Ticket History Entry**: One immutable, append-only audit record for a
  ticket. Attributes: ticket, event type (creation, approval, rejection,
  assignment, reassignment, status change), acting user, timestamp, and
  event-specific details (reason, previous/new status, previous/new
  assignee). Entries are never modified or removed.
- **Approver Designation** *(configuration)*: The rule deciding which Team
  Leader approves a PENDING_APPROVAL ticket — the leader of the team tied
  to the ticket's category when a category-team tie exists, otherwise the
  configurable Support Team Leader.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A ticket created in a "Needs Approval" category reaches
  REJECTED after a Team Leader rejects it, with the reason visible to the
  creator, and the complete trail (creation → rejection) present in its
  history — completable end to end in a single demonstration session.
- **SC-002**: A ticket created in a "no approval needed" category can be
  created (status OPEN), manually assigned, moved through IN_PROGRESS →
  ON_HOLD → DONE by its assignee, with every step present in its history —
  completable end to end in a single demonstration session.
- **SC-003**: 100% of attempted illegal status transitions (e.g., OPEN →
  DONE, DONE → IN_PROGRESS, REJECTED → anything) are refused with a
  message naming the legal transitions from the current status.
- **SC-004**: For any ticket, 100% of the lifecycle actions taken on it
  (creation, approval/rejection, assignments/reassignments, status
  changes) appear as chronological history entries with actor and
  timestamp.
- **SC-005**: A user with the wrong role (e.g., a plain Team Member
  attempting assignment, a non-designated Team Leader attempting
  approval, a non-assigned member attempting a status change) is denied in
  100% of attempts, with each denial explained by role.

## Assumptions

- **Approval routing default**: Specification 002's categories carry no
  team tie, so out of the box every PENDING_APPROVAL ticket routes to the
  configurable Support Team Leader. The category-team routing (leader of
  the team tied to the category) is honored when such a tie exists, and is
  expected to be introduced by a future specification that adds the
  category-to-team link.
- **Assignment does not change status**: Assigning a ticket records the
  assignee but leaves the status OPEN; the transition OPEN → IN_PROGRESS
  is the assigned member's explicit "start work" action. Reassignment of a
  ticket already IN_PROGRESS or ON_HOLD keeps the current status.
- **DONE and REJECTED are terminal**: This specification provides no
  reopen or cancel-from-DONE capability; a follow-up specification would be
  needed to add reopening.
- **Only OPEN tickets receive their first assignment**: First assignment
  applies to OPEN unassigned tickets; reassignment (by Super Admin or
  Support Team Leader) applies to OPEN, IN_PROGRESS, and ON_HOLD tickets.
- **Workable-status definition**: "Workable" for reassignment purposes
  means OPEN, IN_PROGRESS, or ON_HOLD — PENDING_APPROVAL, DONE, and
  REJECTED tickets cannot be (re)assigned.
- **Deactivated category**: Existing tickets keep functioning after their
  category is deactivated; only new ticket creation against that category
  is blocked (consistent with Specification 002's soft-delete contract).
- **Dependencies**: Requires the users, roles, teams, and Support Team
  membership from Specification 001, and the Issue Categories with their
  "Needs Approval" flags from Specification 002.
- **Out of scope**: AI-based assignment selection (separate specification,
  plugs into FR-016's assignment step), ticket comments/discussion,
  notifications, SLA/deadline tracking, attachments, and bulk operations.
