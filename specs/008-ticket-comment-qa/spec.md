# Feature Specification: Ticket Comment Q&A

**Feature Branch**: `008-ticket-comment-qa`

**Created**: 2026-11-07

**Status**: Draft

**Input**: User description: "Add Ticket Comment Q&A capability to the Ticket Management System, completing and extending the communication scope originally defined in 005-ticket-communication-notifications (depends on 001-user-team-management, 003-ticket-core-lifecycle, 005-ticket-communication-notifications)."

> **Dependency note (confirmed)**: The description references a communication/notifications
> feature (`005-ticket-communication-notifications`) that does not exist in this repository —
> `specs/005` is dashboards/ticket-listing, and spec 003 explicitly excluded
> notifications from its scope. No notification mechanism exists in the system today.
> **Confirmed decision**: this spec builds a minimal in-app notification foundation as
> new scope (see FR-017 through FR-025 and FR-030 through FR-032) rather than deferring
> notifications to a follow-up spec.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Support member asks a clarifying question on a ticket (Priority: P1)

A Support Team member is assigned a ticket whose description is incomplete (e.g.
ticket #16 "Network Issues" — a VPN error that needs the reporter's OS, network
type, and failure timestamp before diagnosis can begin). The Support member opens
the ticket detail view, writes a comment asking for the missing details, and marks
it as a Question before posting. The comment appears in the ticket's comment thread,
visibly flagged as a Question, and an "Awaiting response" indicator appears on the
ticket because the ticket creator has not replied yet.

**Why this priority**: This is the core capability the feature exists to provide —
without the ability to post a flagged question and see that a reply is pending, the
clarification loop does not exist. Everything else builds on the comment thread.

**Independent Test**: Can be fully tested by logging in as an assigned Support
member, posting a comment marked as a Question on an assigned ticket, and verifying
the comment renders flagged as a Question with the "Awaiting response" indicator
shown — delivers value (structured clarification request) even if no notification
or leader-visibility story is implemented yet.

**Acceptance Scenarios**:

1. **Given** a ticket assigned to a Support member, **When** the Support member posts
   a comment marked as a Question, **Then** the comment appears in the ticket's
   chronological comment thread with a visible Question badge, attributed to the
   author with their name and role, and timestamped.
2. **Given** a ticket with an unanswered Question (no comment from the expected
   respondent posted after the question), **When** any user who can view the ticket
   opens the ticket detail view, **Then** an "Awaiting response" indicator is visible.
3. **Given** a ticket with an unanswered Question, **When** the ticket creator posts
   a follow-up comment (the answer), **Then** the "Awaiting response" indicator for
   that question clears.
4. **Given** a user posting a comment, **When** they submit an empty comment, **Then**
   the comment is rejected and no entry is created.
5. **Given** a comment posted on a ticket, **When** any user views the thread, **Then**
   comments are displayed in chronological order and cannot be edited or deleted by
   anyone, including Super Admin.

---

### User Story 2 - Ticket creator answers and follows the conversation (Priority: P1)

The ticket creator (a Team Member) receives a question about their ticket, opens the
ticket detail view, spots the flagged Question in the thread, and posts a plain
comment with the requested details. The Support member can then proceed with
diagnosis. The creator can also post their own comments at any time (status
updates, additional context) without any special marking.

**Why this priority**: The clarification loop only delivers value when the creator
can reply — this completes the Q&A exchange that Story 1 starts, so it ships at the
same priority tier.

**Independent Test**: Can be fully tested by logging in as the ticket creator,
reading the flagged question on the ticket detail view, posting a plain comment, and
verifying the comment appears in the thread attributed correctly.

**Acceptance Scenarios**:

1. **Given** a ticket the user created, **When** the creator opens the ticket detail
   view, **Then** the full chronological comment thread is visible, including any
   Question-flagged comments.
2. **Given** a Question posted by the assigned Support member, **When** the creator
   posts a plain (unflagged) comment after it, **Then** the answer is recorded and
   the ticket is no longer indicated as awaiting a response for that question.
3. **Given** a creator viewing their ticket, **When** they write a comment without
   marking it as a Question, **Then** it posts as a regular comment with no Question
   badge.

---

### User Story 3 - Team Leaders and Super Admin have full read visibility without noise (Priority: P2)

A Team Leader (for tickets created by or assigned to members of teams they lead),
the Support Team Leader, and Super Admins can open any ticket within their existing
ticket-visibility scope and read the entire comment thread — including Question
flags and awaiting-response state — without having participated in the conversation
and without receiving a notification for every individual comment. All comments are
also recorded as entries in the ticket's audit history, consistent with existing
status-change and assignment entries.

**Why this priority**: Oversight visibility is a strong requirement but the feature
is usable without it; it extends rather than enables the core loop.

**Independent Test**: Can be fully tested by logging in as a Team Leader with no
comments posted by them, opening a team ticket with an active question, and
verifying the full thread (with Question badge and awaiting-response indicator) is
readable; separately verifying that posting a comment appends a corresponding entry
to the ticket's audit history.

**Acceptance Scenarios**:

1. **Given** a ticket within a Team Leader's visibility scope with an active comment
   thread, **When** the Team Leader opens the ticket detail view, **Then** the
   entire comment thread is readable, including Question flags.
2. **Given** a ticket within a Team Leader's visibility scope, **When** the Team
   Leader posts a comment themselves, **Then** it is accepted (all roles with ticket
   view access may post; there is no read-only commenting tier).
3. **Given** a user without view access to a ticket (per the existing role-based
   ticket visibility rules), **When** they attempt to read or post a comment on that
   ticket, **Then** they are denied — comment access is never broader than ticket
   view access.
4. **Given** any comment posted on a ticket, **When** the ticket's audit history is
   viewed, **Then** a comment entry appears alongside existing status-change and
   assignment entries with author and timestamp.
5. **Given** a comment posted between two participants, **When** a Team Leader or
   Super Admin who did not participate views their notifications, **Then** they have
   NOT received a per-comment notification for it.

---

### User Story 4 - Participants are notified when the conversation needs them (Priority: P2)

When a comment is added to a ticket, the other direct participant is notified: the
ticket creator is notified when someone else (e.g. the assigned Support member)
comments, and the assigned Support member is notified when the creator comments.
When the comment is marked as a Question, the notification to the ticket creator is
distinguishable from a generic comment notification, so it is clear a response is
expected (e.g. "New question on your ticket #16" vs. "New comment on ticket #16").

**Why this priority**: Notifications remove the need for participants to poll the
ticket page, but the thread itself (Stories 1–2) already delivers the core value
for users who visit the ticket.

**Independent Test**: Can be fully tested by posting a plain comment and a
Question-marked comment as the Support member on a ticket, then checking the
creator's notifications: one generic comment notification and one distinguishable
question notification.

**Acceptance Scenarios**:

1. **Given** a ticket with an assigned Support member, **When** the Support member
   posts a comment, **Then** the ticket creator receives a notification about the
   new comment.
2. **Given** a ticket with an assigned Support member, **When** the Support member
   posts a comment marked as a Question, **Then** the ticket creator receives a
   notification distinguishable as a question (not a generic comment notification).
3. **Given** a ticket with an assigned Support member, **When** the creator posts a
   comment, **Then** the assigned Support member receives a notification.
4. **Given** a user who authored a comment, **When** the comment is posted, **Then**
   the author does NOT receive a notification for their own comment.
5. **Given** a ticket with no assigned Support member, **When** the creator posts a
   comment, **Then** no participant notification is sent (no assignee exists to
   notify).

### Edge Cases

- What happens when a Team Leader (not the creator or assignee) posts a comment —
  who is notified? The comment still notifies the other direct participant (creator
  or assignee, whichever did not author it); a leader's comment is treated as
  addressed to the participant awaiting information. If the question-expected
  respondent replies, the awaiting-response indicator clears regardless of who asked.
- How does the system handle a Question marked by the ticket creator (rather than
  Support)? The expected respondent becomes the assigned Support member; if the
  ticket is unassigned, the awaiting-response indicator is not shown (there is no
  expected respondent) and no notification is sent.
- What happens when multiple Questions are asked before any answer? Each
  Question's awaiting-response state is tracked independently by whether the
  expected respondent has commented after it; the ticket shows an awaiting
  indicator while at least one Question remains unanswered.
- How does the system handle a very long comment? Comments have a maximum length
  (assumed 5,000 characters); longer input is rejected with a clear message before
  anything is stored.
- What happens when a commenter loses ticket visibility after posting (e.g. team
  reassignment removes a Team Leader's scope)? Existing comments remain in the
  thread and audit history (immutable record); the former commenter simply loses
  read/post access going forward.
- How does the system handle notifications for the Support Team Leader commenting
  on a ticket they can see but are not a participant on? Per the participant rule
  above: the non-authoring participant is notified; bystanders are not.

## Requirements *(mandatory)*

### Functional Requirements

**Comment thread**

- **FR-001**: System MUST allow any user with view access to a ticket (per the
  existing role-based ticket visibility rules: ticket creator, assigned Support
  member, Team Leader of teams whose members created or are assigned the ticket,
  Support Team Leader, Super Admin) to post a plain-text comment on that ticket.
- **FR-002**: System MUST deny comment read and post access to any user who does
  not have view access to the ticket — comment access MUST NOT be broader than
  ticket view access.
- **FR-003**: System MUST store each comment with its author, creation timestamp,
  the ticket it belongs to, and the comment text.
- **FR-004**: System MUST support line breaks within comment text (plain text;
  no rich-text or markdown formatting in v1).
- **FR-005**: System MUST display comments in chronological order in the ticket
  detail view, attributed to the author with name and role (e.g. "Rahul Verma
  (Support)") and timestamped.
- **FR-006**: System MUST record every posted comment as an entry in the ticket's
  audit history, consistent with existing history entries for status changes and
  assignments.
- **FR-007**: System MUST reject empty comments (whitespace-only counts as empty).
- **FR-008**: System MUST reject comments exceeding a maximum length of 5,000
  characters.
- **FR-009**: System MUST NOT allow any user, including Super Admin, to edit or
  delete a posted comment (audit integrity).

**Question/Answer framing**

- **FR-010**: System MUST allow a comment author to mark their comment as a
  Question at posting time.
- **FR-011**: System MUST visually flag Question comments (badge/icon) in the
  thread so responders can spot that a reply is expected.
- **FR-012**: Answering MUST be a subsequent comment in the same chronological
  thread — no reply-threading or explicit question-to-answer linking in v1.
- **FR-013**: System MUST determine the expected respondent of a Question as: the
  ticket creator, unless the question author IS the ticket creator, in which case
  the assigned Support member.
- **FR-014**: System MUST show an "Awaiting response" indicator on the ticket
  detail view while at least one Question's expected respondent has not posted any
  comment after that Question.
- **FR-015**: System MUST clear the awaiting-response indication once the expected
  respondent posts any comment after the Question.
- **FR-016**: System MUST NOT show an awaiting-response indicator for a Question
  whose expected respondent does not exist (e.g. a creator-marked Question on an
  unassigned ticket).

**Notifications**

- **FR-017**: System MUST maintain per-user notifications, each with a recipient,
  a type, a human-readable message, a reference to the originating ticket, a
  created timestamp, and a read/unread state.
- **FR-018**: When a comment is posted on a ticket with an assigned Support
  member, system MUST notify the other direct participant: the ticket creator when
  a non-creator comments; the assigned Support member when the creator comments.
- **FR-019**: When a Question-marked comment is posted, the notification to the
  ticket creator MUST be distinguishable from a generic comment notification (a
  distinct question-notification type).
- **FR-020**: System MUST NOT notify a user for their own comment.
- **FR-021**: System MUST NOT send per-comment notifications to Team Leaders or
  Super Admins who are not the direct participant being notified — they retain
  visibility by opening the ticket, not via per-comment pings.
- **FR-022**: When the creator comments on an unassigned ticket, system MUST NOT
  send a participant notification (no assignee exists).
- **FR-023**: A user MUST be able to see their own notifications (most recent
  first) and distinguish unread from read ones.
- **FR-024**: A user MUST be able to mark a notification as read.
- **FR-025**: System MUST surface the count of unread notifications to the logged-in
  user so new activity is noticeable without visiting each ticket.

**Comment composer UI**

- **FR-026**: The comment thread and composer MUST live on the existing ticket
  detail view — no separate page.
- **FR-027**: The composer MUST provide a text input, an optional "Mark as
  question" toggle, and a submit action, consistent with the established design
  system.
- **FR-028**: Posting MUST show an in-progress state, confirm success with a
  toast (e.g. "Comment added"), and surface failures with a clear error message
  without losing the entered text.
- **FR-029**: The thread area MUST show a loading state while comments are being
  fetched.

**Notification mechanism (new foundation — see dependency note)**

- **FR-030**: System MUST provide a way for a logged-in user to view their
  notifications (a notification list view accessible from the application shell).
- **FR-031**: Notification creation MUST be atomic with the action that causes it
  (a comment post either produces its notifications or none, never a partial
  result visible to users).
- **FR-032**: Notification failures MUST NOT prevent the comment from being
  posted or surface as errors to the commenting user.

### Key Entities *(include if feature involves data)*

- **Ticket Comment**: A plain-text, immutable message attached to one ticket;
  attributed to one author (user); carries a creation timestamp and a
  is-question flag; ordering is by creation time.
- **Notification**: A per-recipient record of an event that concerns them
  (new comment, new question); carries a type, message, ticket reference, created
  timestamp, and read/unread state; belongs to exactly one recipient user.
- **Ticket**: Existing entity; gains a comment collection and, derived from
  comments, an awaiting-response state (not stored separately — computed from the
  question/answer ordering).
- **User**: Existing entity; gains a notification collection. Roles and team
  leadership relationships are as defined in feature 001.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A Support member can post a Question-marked comment on an assigned
  ticket and the ticket creator can reply with a plain comment, completing the
  exchange in a single session without leaving the ticket detail view.
- **SC-002**: 100% of comments posted to a ticket appear, in chronological order
  with author name, role, and timestamp, to every user who has view access to that
  ticket.
- **SC-003**: A Team Leader or Super Admin can read the entire comment thread of
  any ticket within their visibility scope in one page load, and receive zero
  per-comment notifications for comments they did not participate in.
- **SC-004**: A Question-marked comment produces a notification to the ticket
  creator that is distinguishable from a plain comment notification in 100% of
  cases.
- **SC-005**: The "Awaiting response" indicator is shown whenever a Question's
  expected respondent has not replied and clears immediately after they do —
  verifiable on every ticket detail view.
- **SC-006**: Every posted comment appears as an entry in the ticket's audit
  history alongside status-change and assignment entries (100% of comments).
- **SC-007**: A user without ticket view access can neither read nor post comments
  on that ticket (verified across all role combinations).

## Assumptions

- **Notification foundation is new scope (confirmed)**: The description assumed a
  notification mechanism from a prior communication feature, but none exists in the
  codebase. Per the confirmed decision, this spec includes a minimal in-app
  notification foundation (list, unread count, mark-as-read). In-app only — no
  email or external delivery.
- **Immutable comments** (no edit, no delete, for any role) per the description;
  the description asked to confirm this during `/speckit-clarify` if an edit
  window is desired — carried into clarify.
- **No per-comment notifications for leaders/admins** is the confirmed default per
  the description (digest/opt-in alternatives belong in clarify if wanted).
- Questions are asked about the *current* thread state: a Question asked before an
  assignee exists keeps its awaiting-response logic tied to the expected
  respondent determined at view time (creator, or assignee when the creator asked).
- Comments are plain text with preserved line breaks; @mentions are out of scope
  for v1 (explicitly listed by the description).
- Comment length limit of 5,000 characters is an industry-reasonable default, not
  a business-sourced number.
- Attachments, typing indicators, rich text, and comment editing/deletion are
  explicitly out of scope per the description.
- Audit-history comment entries follow the existing ticket-history entry shape
  (actor, action type, timestamp, detail), extended with a comment reference.
