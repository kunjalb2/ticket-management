# Feature Specification: Dashboards, Ticket Listing & Reporting

**Feature Branch**: `005-dashboards-ticket-listing-reporting`

**Created**: 2026-10-31

**Status**: Draft

**Input**: User description: "Build Dashboards, Ticket Listing & Reporting for the Ticket Management System (depends on 003-ticket-core-lifecycle, 004-ai-ticket-assignment). Role-based dashboards: Super Admin (total/open/in-progress/on-hold/completed ticket counts, team-wise stats, member-wise workload/performance, pending approvals count). Team Leader (tickets raised by their team, pending-approval queue, approved/rejected history, team status overview). Support Team member (assigned tickets, new/pending, in-progress, on-hold, completed, priority-wise breakdown). Member (tickets they raised, current status, tickets awaiting response, recent activity feed). Ticket listing & filters (shared view, permission-scoped): Search by Ticket ID or Description. Filter by Status, Priority, Issue Category, Assigned Member, Team, Date Range (combinable). Sort by Priority, Creation Date, Last Updated Date. Success criteria: each role sees only their permitted dashboard data; the shared ticket list correctly narrows results when combining 3+ filters simultaneously and sorting by Priority."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Super Admin sees the organization-wide dashboard (Priority: P1)

A signed-in Super Admin opens their dashboard and sees, at a glance: total
ticket count and counts by status (Open, In Progress, On Hold, Completed,
plus Pending Approval and Rejected), a pending-approvals count, team-wise
statistics (each team's ticket volume and status distribution), and
member-wise workload/performance for Support Team members (currently
assigned open tickets, completed tickets, and average completion time per
member). Every number reflects live ticket data and every team and member
in the organization.

**Why this priority**: The Super Admin view is the widest and strictest
permission test — it exercises the full aggregation surface (status counts,
team stats, member workload, approvals) that all other roles see narrower
versions of.

**Independent Test**: Can be fully tested by seeding tickets across two
teams and several statuses, signing in as a Super Admin, and verifying each
counted figure and each per-team/per-member aggregate against the seed data.

**Acceptance Scenarios**:

1. **Given** tickets exist in every status (Open, Pending Approval, In
   Progress, On Hold, Completed/Done, Rejected), **When** a Super Admin
   views their dashboard, **Then** a count is shown for each status and the
   counts sum to the total ticket count.
2. **Given** two teams with different ticket volumes, **When** a Super
   Admin views the team-wise stats, **Then** each team shows its own ticket
   count and status distribution, and no team is omitted.
3. **Given** three Support Team members with different assigned and
   completed ticket counts, **When** a Super Admin views member-wise
   workload/performance, **Then** each member shows their assigned open
   ticket count, completed ticket count, and average completion time.
4. **Given** two tickets in PENDING_APPROVAL status, **When** a Super Admin
   views their dashboard, **Then** the pending approvals count shows 2.
5. **Given** an organization with zero tickets, **When** a Super Admin
   views their dashboard, **Then** all counts render as zero without
   errors or empty-view failures.

---

### User Story 2 - Team Leader sees their team's dashboard (Priority: P1)

A signed-in Team Leader (leader of a regular team whose members raise
tickets) opens their dashboard and sees: tickets raised by members of their
team (with a status overview/breakdown for the team), their
pending-approval queue (tickets awaiting their decision), and a history of
their past approval decisions (approved and rejected, with the ticket and
the date of the decision). They see data only for their own team.

**Why this priority**: The approval queue is a daily working surface — a
Team Leader blocked from seeing pending tickets stalls the whole team's
ticket flow.

**Independent Test**: Can be fully tested by signing in as a Team Leader
with seeded pending tickets in their team and another team, and verifying
the queue contains only their team's pending tickets and the decision
history matches their recorded decisions.

**Acceptance Scenarios**:

1. **Given** members of Team Leader's team have raised tickets in various
   statuses, **When** the Team Leader views their dashboard, **Then** the
   team status overview counts only their team's tickets and breaks them
   down by status.
2. **Given** three tickets in PENDING_APPROVAL — two from the Team
   Leader's team and one from another team — **When** the Team Leader views
   the pending-approval queue, **Then** exactly the two tickets from their
   team appear, and the third does not.
3. **Given** the Team Leader previously approved one ticket and rejected
   another, **When** they view their decision history, **Then** both
   decisions are listed with the ticket reference, the decision, and the
   date.
4. **Given** the pending-approval queue is empty, **When** the Team Leader
   views their dashboard, **Then** the queue shows an empty state rather
   than an error.

---

### User Story 3 - Support Team member sees their work dashboard (Priority: P1)

A signed-in Support Team member opens their dashboard and sees the tickets
assigned to them, grouped by status (new/pending action, In Progress, On
Hold, Completed), plus a priority-wise breakdown of their assigned tickets
(Low, Medium, High, Critical). They see only their own assigned work — not
teammates' tickets.

**Why this priority**: This is the Support member's primary daily view; it
directly drives what they work on next.

**Independent Test**: Can be fully tested by assigning a known mix of
tickets (statuses × priorities) to one Support member and a different set
to a teammate, then verifying the dashboard shows exactly the first
member's tickets in the correct groups and breakdowns.

**Acceptance Scenarios**:

1. **Given** a Support member is assigned tickets across In Progress, On
   Hold, and Done, **When** they view their dashboard, **Then** each status
   group shows exactly their tickets in that status.
2. **Given** a Support member is assigned tickets of priorities Low, High,
   and Critical, **When** they view the priority-wise breakdown, **Then**
   the counts per priority match the assigned tickets and zero is shown
   for Medium.
3. **Given** a teammate of the same Support team holds assigned tickets,
   **When** the Support member views their dashboard, **Then** none of the
   teammate's tickets appear in any group or breakdown.
4. **Given** tickets that are unassigned or assigned to other members,
   **When** the Support member views the new/pending group, **Then** only
   their own not-yet-started assigned tickets are counted.

---

### User Story 4 - Team Member sees their raised-tickets dashboard (Priority: P2)

A signed-in Team Member opens their dashboard and sees: the tickets they
personally raised, each with its current status, a count of their tickets
awaiting a response (raised but not yet picked up/being worked), and a
recent activity feed of events on their tickets (creation, approval,
rejection, assignment, status changes) ordered newest first.

**Why this priority**: Valuable to the largest user group, but each element
is a filtered/aggregated view of the ticket data the earlier stories
already prove is reachable — it can ship immediately after the P1 stories
without blocking anyone's operational flow.

**Independent Test**: Can be fully tested by signing in as a Team Member
who raised a known set of tickets, verifying the status listing and
awaiting-response count, and confirming the activity feed lists their
tickets' events newest-first.

**Acceptance Scenarios**:

1. **Given** a Team Member raised five tickets in mixed statuses, **When**
   they view their dashboard, **Then** all five appear with their correct
   current statuses, and no ticket raised by anyone else appears.
2. **Given** three of the member's tickets are OPEN with no assignee and
   two are In Progress, **When** they view their dashboard, **Then** the
   "awaiting response" count is 3.
3. **Given** events have occurred on the member's tickets (creation,
   approval, assignment, a status change), **When** they view the recent
   activity feed, **Then** events are listed newest first with the ticket,
   the event, and when it happened.
4. **Given** activity exists on tickets the member did NOT raise, **When**
   the member views their feed, **Then** those events do not appear.

---

### User Story 5 - Any user searches, filters, and sorts the shared ticket list (Priority: P1)

Every role (Super Admin, Support Team Leader, Team Leader, Support Team
member, Team Member) opens one shared ticket list view. It always shows
only the tickets their role is permitted to see (permission-scoped):
Super Admin and Support Team Leader see all tickets; Team Leader sees their
team's tickets; Support Team member sees tickets assigned to them; Team
Member sees tickets they raised. Within that scope the user can:

- Search by Ticket ID or by words in the Description.
- Filter by Status, Priority, Issue Category, Assigned Member, Team, and a
  Creation-Date range — any combination of these at once.
- Sort by Priority, Creation Date, or Last Updated Date.

**Why this priority**: The shared list is the single surface every role
touches, and the combined-filter + sort correctness is the feature's
explicit success criterion.

**Independent Test**: Can be fully tested by seeding tickets with varied
statuses/priorities/categories/assignees/teams/dates, signing in as each
role, applying a combination of three or more filters plus a Priority sort,
and verifying the result set is exactly the permission-scoped intersection
in the expected order.

**Acceptance Scenarios**:

1. **Given** seeded tickets across all roles, **When** a Team Member views
   the ticket list, **Then** only tickets they raised appear; the same
   check for a Team Leader shows only their team's tickets; for a Support
   member only their assigned tickets; and for a Super Admin all tickets.
2. **Given** tickets with IDs containing a search term and tickets whose
   descriptions contain it, **When** the user searches by that term,
   **Then** matching tickets by ID or description are returned.
3. **Given** a Support Team member and filters Status = Open AND Priority =
   High AND Date Range = last 7 days applied together, **When** the list
   refreshes, **Then** only their own assigned tickets that satisfy all
   three conditions simultaneously appear.
4. **Given** the same filtered result set, **When** the user sorts by
   Priority, **Then** tickets are ordered Critical → High → Medium → Low
   (or the exact reverse when ascending is chosen), and ties keep a stable,
   predictable order.
5. **Given** filters by Issue Category and Assigned Member applied together
   with a Team filter, **When** the user views the results, **Then** only
   tickets matching all three appear — filters narrow the set, they never
   widen it.
6. **Given** filters that match no ticket in the user's scope, **When** the
   list refreshes, **Then** an explicit "no tickets match" empty state is
   shown with the active filters visible, and the user can clear filters to
   recover the full scoped list.
7. **Given** a Support Team member viewing the shared list, **When** they
   attempt to filter by Team or Assigned Member beyond their own, **Then**
   the results remain confined to their permission scope (a scoping filter
   cannot expand visibility).

### Edge Cases

- What happens when a dashboard aggregate references data the user lost
  access to mid-session (e.g., a member is deactivated)? Counts and lists
  MUST reflect the user's current permissions at load time, not stale
  cached role data.
- What happens when a ticket's assignee is later unassigned? It stops
  counting toward that member's workload immediately.
- What happens when two tickets share the same priority during a Priority
  sort? Ordering MUST be deterministic (stable tie-break by creation date,
  newest first) so repeated views show the same order.
- What happens when the date-range filter has only a start or only an end
  date? The open-ended side applies alone (e.g., "from Oct 1" means Oct 1
  onward).
- What happens when a search term is empty or only whitespace? The search
  is ignored and the list behaves as unsearched.
- What happens when a Support member has zero assigned tickets? Their
  dashboard shows explicit zero/empty states for every group and the
  priority breakdown — never blank panes or errors.
- What happens when dashboard data changes (a ticket is completed) while
  the user is viewing the dashboard? The next refresh of the view reflects
  the change; no requirement for live push updates.

## Requirements *(mandatory)*

### Functional Requirements

**Dashboards**

- **FR-001**: System MUST render a distinct dashboard per role — Super
  Admin, Team Leader, Support Team member, Team Member — determined solely
  by the signed-in user's role, and a user MUST NOT be able to obtain
  another role's dashboard data.
- **FR-002**: The Super Admin dashboard MUST show: total ticket count;
  counts per status (Open, In Progress, On Hold, Completed, Pending
  Approval, Rejected); a pending-approvals count; team-wise statistics
  (per team: ticket volume and status distribution); and member-wise
  workload/performance for Support Team members (assigned open count,
  completed count, average completion time).
- **FR-003**: The Team Leader dashboard MUST show: their team's raised
  tickets with a status overview; their pending-approval queue; and their
  past approval/rejection decision history (ticket, decision, date).
- **FR-004**: The Support Team member dashboard MUST show: tickets assigned
  to them grouped by status (new/pending, In Progress, On Hold,
  Completed), and a priority-wise breakdown (Low/Medium/High/Critical) of
  their assigned tickets.
- **FR-005**: The Team Member dashboard MUST show: tickets they raised with
  current statuses; a count of their tickets awaiting a response; and a
  recent activity feed of events on their tickets, newest first.
- **FR-006**: Every dashboard MUST scope all figures to the viewer's
  permission boundary: Super Admin = whole organization; Team Leader =
  their team; Support Team member = their own assignments; Team Member =
  their own raised tickets.
- **FR-007**: All dashboard counts MUST reflect ticket data as of the time
  the dashboard is loaded, and re-rendering the dashboard MUST show
  current values.

**Ticket Listing, Search, Filters, Sorting**

- **FR-008**: System MUST provide one shared ticket list view used by all
  roles, whose visible result set is always restricted to the viewer's
  permission scope before any filtering is applied.
- **FR-009**: The list MUST support free-text search that matches either
  Ticket ID or ticket Description, and the search MUST combine with other
  filters (AND semantics).
- **FR-010**: The list MUST support filtering by Status, Priority, Issue
  Category, Assigned Member, Team, and a Creation-Date range.
- **FR-011**: All filters MUST be combinable — applying N filters
  simultaneously MUST return only tickets satisfying every applied filter
  within the permission scope.
- **FR-012**: A date range MUST accept a start-only, end-only, or both-
  bounds form, and open-ended bounds MUST behave as unbounded on the
  missing side.
- **FR-013**: The list MUST support sorting by Priority, Creation Date, or
  Last Updated Date, each selectable in ascending or descending order.
- **FR-014**: Priority sort MUST order tickets by the defined severity
  ranking (Critical > High > Medium > Low), not alphabetically, and MUST
  use a deterministic tie-break so repeated views show the same order.
- **FR-015**: The list MUST indicate the active search/filters and provide
  a way to clear them and return to the full permission-scoped list.
- **FR-016**: Filter option lists (statuses, priorities, categories,
  members, teams) MUST be meaningful to the viewer's role — e.g., a Team
  Member is not offered a Team filter that could widen their scope.

**Reporting**

- **FR-017**: The Super Admin's team-wise and member-wise statistics MUST
  be presented as a report view the admin can read without opening
  individual tickets (per-team volume/status distribution; per-member
  assigned/completed/average completion time).
- **FR-018**: The Team Leader's approved/rejected history MUST be presented
  as a reviewable report of their decisions over time.

### Key Entities *(include if feature involves data)*

- **Ticket** (from 003, unchanged): carries ID, description, status
  (Open/Pending Approval/In Progress/On Hold/Done/Rejected), priority
  (Low/Medium/High/Critical), issue category, creator, current assignee,
  team, creation timestamp, and last-updated timestamp. This feature reads
  tickets; it does not modify them.
- **Ticket History Entry** (from 003): the per-ticket event log (creation,
  approval/rejection, assignment, AI recommendation/override per 004,
  status transitions) — the source for activity feeds and decision
  history.
- **User** (from 001): with role (Super Admin, Support Team Leader, Team
  Leader, Support Team member, Team Member), team membership, and active
  status — the basis of all permission scoping.
- **Team** (from 001): the grouping used for team-wise stats and Team
  Leader scoping.
- **Issue Category** (from 002): the filter dimension and a grouping key
  for reporting.
- **Dashboard View** *(new, derived)*: a per-role aggregation of ticket
  data computed at read time from the entities above; holds no independent
  state of its own.
- **Member Workload/Performance Record** *(new, derived)*: per Support
  member aggregates — currently assigned open tickets, completed tickets,
  average completion time (time from assignment/creation to Done) —
  computed from ticket and history data.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Each role's dashboard shows only data within that role's
  permission scope — verified by signing in as each of the four roles and
  confirming zero out-of-scope tickets, members, or teams appear in any
  dashboard figure (100% of cross-role leak checks pass).
- **SC-002**: The shared ticket list returns the exactly-correct result
  set when any 3+ filters are applied simultaneously with Priority sorting
  — verified against hand-computed expected results from seeded data, with
  zero discrepancies across all tested combinations.
- **SC-003**: A user can find a specific ticket in the shared list in
  under 15 seconds using search or filters (including filter selection),
  measured over representative seeded data.
- **SC-004**: Any dashboard or list view renders its data within 3 seconds
  under representative seeded volume (hundreds of tickets, multiple teams
  and members).
- **SC-005**: Applying or clearing any filter or sort updates the visible
  list in place (the user never has to leave and reopen the view to see
  the effect), and the displayed order
  matches the selected sort deterministically on repeated views.
- **SC-006**: 100% of empty-state cases (no tickets, no assignments, no
  pending approvals, no filter matches) render an explicit, understandable
  empty state rather than an error or a blank pane.

## Assumptions

- "Completed" in dashboard counts maps to the existing DONE status from
  003; the status vocabulary is exactly: Open, Pending Approval, In
  Progress, On Hold, Done, Rejected.
- "New/pending" in the Support member dashboard means their assigned
  tickets that are OPEN (assigned but work not yet started).
- "Tickets awaiting response" on the Member dashboard means their raised
  tickets in OPEN status with no assignee yet (raised, nobody picked up).
- Role definitions, teams, and approval workflow come from features 001–
  003 unchanged; this feature adds no new roles, statuses, or approval
  rules.
- Reporting in this feature means the in-app statistical views described
  (team-wise, member-wise, decision history); file-export (CSV/PDF) of
  reports is out of scope for v1.
- Dashboards reflect data at load/refresh time; real-time push updates are
  out of scope for v1.
- Support Team Leader (the leader of the Support team) uses the Super
  Admin-style all-tickets visibility for the shared list, consistent with
  their override rights in 003/004; their dashboard needs are covered by
  the Support member dashboard plus the all-scope list.
- A Team Leader belongs to exactly one team (per 001), so "their team" is
  unambiguous.
- Average completion time is computed from ticket history as the elapsed
  time from assignment (or creation, if never reassigned) to reaching
  DONE, averaged per member over completed tickets.
