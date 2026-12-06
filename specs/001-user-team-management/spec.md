# Feature Specification: User & Team Management

**Feature Branch**: `[001-user-team-management]`

**Created**: 2026-10-30

**Status**: Draft

**Input**: User description: "Build the User & Team Management foundation for a Ticket Management System. Roles: Super Admin, Team Leader, Team Member. Capabilities: team provisioning, user management, team member visibility, Support member skill profiles, server-side role enforcement."

## Clarifications

### Session 2026-10-30

- Q: How many Team Leaders can a single team have? → A: Multiple Team
  Leaders per team are allowed (the earlier "one leader per team" reading is
  incorrect); leadership is a many-to-many relationship, not a single leader
  link on the team.
- Q: Can one person be a Team Leader of more than one team at the same time?
  → A: Yes, without restriction.
- Q: Who is eligible to be assigned as a team's leader? → A: Any active user
  with the Team Leader role, regardless of their own team membership;
  leadership does not imply membership.
- Q: Are there limits on how many leaders a team can have? → A: No — any
  number of leaders, including zero (no minimum, no maximum).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Super Admin provisions teams (Priority: P1)

A Super Admin signs in with their credentials and creates the teams that
reflect the organization's structure (e.g., PHP, Java, .NET, QA, Support). For
each team they set a name and description, and assign Team Leaders — any
number, including none, and the same person may lead several teams. They can
later rename or edit a team, add or remove leaders, or deactivate a team that
is no longer in use.

**Why this priority**: Teams are the organizational backbone — users, roles,
and every future ticket capability depend on teams existing first. Nothing
else in the system can be provisioned without them.

**Independent Test**: Can be fully tested by signing in as a Super Admin,
creating a team, assigning a leader, editing it, and deactivating it. Delivers
a usable organizational structure even if no other capability is built yet.

**Acceptance Scenarios**:

1. **Given** the Super Admin is signed in, **When** they create a team named
   "PHP" with a description, **Then** the team appears in the team list as
   active with no leader assigned yet.
2. **Given** a team exists with members, **When** the Super Admin assigns two
   Team Leader-role users as its leaders, **Then** the team shows both users
   as leaders simultaneously.
3. **Given** a Team Leader who currently leads team "PHP", **When** the Super
   Admin also assigns them as a leader of team "Java", **Then** the user
   leads both teams at the same time.
4. **Given** a team exists named "QA", **When** the Super Admin creates
   another team named "QA", **Then** the system rejects the creation and
   explains the name is already in use.
5. **Given** an active team exists, **When** the Super Admin deactivates it,
   **Then** the team is marked inactive and can no longer be selected for new
   assignments, but its existing members remain attached to it.
6. **Given** a user who is NOT a Super Admin is signed in, **When** they
   attempt to create, edit, or deactivate a team, **Then** the system rejects
   the action and no change occurs.

---

### User Story 2 - Super Admin manages users, roles, and team assignment (Priority: P1)

A Super Admin creates user accounts for staff, setting each person's full
name, email, password, role (Super Admin, Team Leader, or Team Member), and —
for Team Leaders and Team Members — the single team they belong to. They can
edit any of these later and deactivate users who leave, or reactivate them
when they return.

**Why this priority**: People cannot raise tickets, lead teams, or hold any
role in the system until their accounts exist with the correct role and team
assignment. This is the second half of the provisioning path required by the
overall success criterion.

**Independent Test**: Can be fully tested by signing in as a Super Admin,
creating a Team Leader and three Team Members for an existing team, editing
one member's team, and deactivating one member. Delivers a fully provisioned
staff roster even if no other capability is built yet.

**Acceptance Scenarios**:

1. **Given** an active team exists, **When** the Super Admin creates a user
   with a unique email, role "Team Member", and that team, **Then** the user
   appears in the team's roster and can sign in with the given credentials.
2. **Given** a user already exists with a given email, **When** the Super
   Admin creates another user with the same email, **Then** the system rejects
   the creation and explains the email is already in use.
3. **Given** a Team Member exists, **When** the Super Admin edits the user's
   team assignment to a different team, **Then** the user belongs only to the
   new team and no longer appears in the old team's roster.
4. **Given** an active user exists, **When** the Super Admin deactivates them,
   **Then** that user can no longer sign in, and any session they had open
   stops working.
5. **Given** exactly one active Super Admin account exists, **When** the
   Super Admin attempts to deactivate it, **Then** the system rejects the
   action and explains at least one active Super Admin must remain.
6. **Given** a user who is NOT a Super Admin is signed in, **When** they
   attempt to create, edit, or deactivate another user, **Then** the system
   rejects the action and no change occurs.

---

### User Story 3 - Team Leader views the rosters of teams they lead (Priority: P2)

A Team Leader signs in and views the list of members of each team they lead —
names, emails, and roles — so they know who is on those teams. A leader may
lead several teams and switch between their rosters. A leader who is not a
member of a team they lead sees that team's roster without being listed in
it (leadership does not imply membership). The view is read-only: the leader
cannot add, remove, or edit members, and cannot see the roster of any team
they do not lead.

**Why this priority**: Useful for the leader's day-to-day awareness and it
proves team-scoped, role-scoped visibility works, but the system is still
fully provisionable without it (P1 stories alone satisfy the success
criterion).

**Independent Test**: Can be fully tested by signing in as a Team Leader who
leads two teams, viewing both member lists, and attempting (unsuccessfully)
to modify membership or view a team they do not lead. Delivers leader
visibility independently of skill profiles.

**Acceptance Scenarios**:

1. **Given** a Team Leader leads team "PHP" and the team has three members,
   **When** the leader opens PHP's member list, **Then** they see exactly the
   three members of "PHP" with name, email, and role.
2. **Given** a Team Leader leads both "PHP" and "Java", **When** they view
   their team list, **Then** they can open both rosters.
3. **Given** a Team Leader leads only "PHP" and is not a member of "PHP",
   **When** they open PHP's member list, **Then** they see the members and
   are not listed among them.
4. **Given** a Team Leader of team "PHP" is signed in, **When** they attempt
   to view the member list of a team they do not lead, **Then** the system
   rejects the request.
5. **Given** a Team Leader is signed in, **When** they attempt to add, remove,
   or edit a member of a team they lead, **Then** the system rejects the
   action and no change occurs.
6. **Given** a Team Leader is removed as leader of "PHP" by a Super Admin,
   **When** they next attempt to view PHP's roster, **Then** the system
   rejects the request.

---

### User Story 4 - Support Team member maintains a skill profile (Priority: P2)

A member of the Support Team signs in and creates their own skill profile: a
list of skill tags (e.g., PHP, Java, .NET, QA, Database), years of experience,
and a free-text bio. They can update it any time. Only Support Team members
have skill profiles; members of other teams do not see or manage one.

**Why this priority**: The profile is required groundwork for future
AI-assisted matching (out of scope here), but nothing in the current success
criterion beyond one member saving a profile depends on the earlier stories
being more than provisionable.

**Independent Test**: Can be fully tested by signing in as a Support Team
member, saving a skill profile, signing out and back in, and verifying the
saved values. Delivers a persistent skill profile independently of team/user
management screens (given the account exists).

**Acceptance Scenarios**:

1. **Given** a Support Team member is signed in and has no profile yet,
   **When** they submit skills ["Database", "QA"], 5 years of experience, and
   a short bio, **Then** the profile is saved and shown back to them.
2. **Given** a Support Team member has a saved profile, **When** they change
   the years of experience from 5 to 6 and save, **Then** the profile shows
   the updated value and the skills and bio are unchanged.
3. **Given** a Team Member of a non-Support team is signed in, **When** they
   attempt to create or view a skill profile, **Then** the system rejects the
   request.
4. **Given** a Support Team member submits a profile with no skill tags,
   **When** they save, **Then** the system rejects the submission and explains
   at least one skill tag is required.

---

### Edge Cases

- What happens when a Super Admin deactivates a team whose Team Leader is
  active? The leader keeps their account and role but the team is inactive;
  the leader's team-scoped view shows the team as inactive.
- What happens when the Super Admin assigns a leader who already leads other
  teams? The user gains leadership of the new team in addition to their
  existing ones; existing leaderships are unchanged.
- How does the system handle deactivating users such that a team has no
  active leaders left? The team is shown as having no leaders, and the Super
  Admin can assign new leaders; nothing else about the team changes.
- How does the system handle a team leader who is not a member of the team
  they lead? They can view that team's roster but are not listed in it;
  their own membership team is unaffected.
- What happens when a user is deactivated while signed in? Their session is
  terminated immediately; further requests are rejected.
- What happens when a Team Member is moved from the Support team to another
  team? Their skill profile is retained but no longer editable or visible to
  them; if they are moved back to Support, it becomes active again.
- How does the system handle a sign-in attempt with a valid email and wrong
  password, repeated many times? Repeated failures are rate-limited after a
  small number of attempts within a short window.
- What happens when a Super Admin tries to change their own role to a
  non-admin role while they are the only active Super Admin? The system
  rejects the change for the same reason as deactivation (FR-010).

## Requirements *(mandatory)*

### Functional Requirements

**Teams**

- **FR-001**: System MUST allow a Super Admin to create a team with a unique
  name and an optional description.
- **FR-002**: System MUST allow a Super Admin to edit a team's name and
  description.
- **FR-003**: System MUST allow a Super Admin to deactivate a team and
  reactivate it. Deactivated teams MUST NOT be selectable for new user or
  leader assignments.
- **FR-004**: System MUST allow a team to have zero or more Team Leaders,
  with no minimum or maximum limit on the number of leaders per team.
- **FR-005**: System MUST allow a user with the Team Leader role to lead
  multiple teams simultaneously, and MUST NOT require a leader to be a
  member of the teams they lead; leadership and membership are independent
  relationships.

**Users**

- **FR-006**: System MUST allow a Super Admin to create a user with full
  name, email, password, role, and (for Team Leader and Team Member roles) a
  single team assignment.
- **FR-007**: System MUST enforce unique email addresses across all users.
- **FR-008**: System MUST allow a Super Admin to edit a user's name, email,
  role, team, and active status, and to reset their password.
- **FR-009**: System MUST ensure a Team Member or Team Leader belongs to
  exactly one team; only Super Admins MUST be exempt from team assignment.
- **FR-010**: System MUST prevent deactivating or demoting the last active
  Super Admin.
- **FR-011**: System MUST allow a Super Admin to deactivate a user and
  reactivate them. Deactivated users MUST NOT be able to sign in, and any
  active session MUST be terminated upon deactivation.

**Role enforcement**

- **FR-012**: System MUST enforce every role and team-scoped permission on
  the server for each request. Requests lacking the required role MUST be
  rejected with no state change, regardless of what the client interface
  permits the user to attempt. Client-side restrictions MUST be treated as
  convenience only, never as the enforcement mechanism.

**Team Leader visibility**

- **FR-013**: System MUST allow a Team Leader to view a read-only roster
  (name, email, role per member) of each team they lead.
- **FR-014**: System MUST prevent a Team Leader from viewing the roster of
  any team they do not lead and from modifying any team's membership.

**Skill profiles**

- **FR-015**: System MUST allow a member of the Support Team to create and
  update their own skill profile consisting of at least one skill tag, years
  of experience, and a free-text bio.
- **FR-016**: System MUST restrict skill profiles to users whose assigned
  team is the Support Team; all other roles MUST be denied profile access.
- **FR-017**: System MUST retain exactly one skill profile per Support Team
  member (creating again updates the existing one).

**Authentication**

- **FR-018**: System MUST authenticate users by email and password before any
  capability is available. Unauthenticated requests MUST be rejected.
- **FR-019**: System MUST store passwords in a secure one-way form and MUST
  NEVER display or return a password in any response or log.
- **FR-020**: System MUST invalidate a user's session when the user is
  deactivated or their password is reset, and MUST rate-limit repeated failed
  sign-in attempts.

### Key Entities *(include if feature involves data)*

- **User**: A person with an account. Attributes: full name, email (unique),
  password (secure one-way form), role (Super Admin, Team Leader, Team
  Member), single team membership (required for Team Leader and Team Member,
  absent for Super Admin), active status. A Team Leader may additionally lead
  any number of teams (many-to-many; independent of their membership).
- **Team**: An organizational unit (e.g., PHP, Java, .NET, QA, Support).
  Attributes: name (unique), description, active status, zero or more Team
  Leaders (Users with the Team Leader role), and many member Users.
- **Skill Profile**: A Support Team member's professional profile. Attributes:
  one or more skill tags, years of experience, free-text bio. Owned by exactly
  one User; exists only for Support Team members.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A Super Admin can provision a brand-new team — the team, at
  least one leader, and three members — end-to-end through the application
  interface in under 5 minutes, with no direct database access at any step.
- **SC-002**: 100% of unauthorized actions attempted by a signed-in user
  outside their permitted role or team scope are rejected with no change to
  any data (verified by attempting each role-restricted action with each
  non-privileged role).
- **SC-003**: A Team Leader sees the complete, current roster of a team they
  lead within 3 seconds of opening it, and never sees the roster of any team
  they do not lead.
- **SC-004**: A Support Team member can save a complete skill profile in
  under 2 minutes, and the saved values are returned exactly as entered after
  signing out and back in.
- **SC-005**: A deactivated user cannot complete sign-in, and an existing
  session stops working immediately (within one subsequent request).

## Out of Scope

The following are covered by separate future specifications and MUST NOT be
built as part of this feature:

- Ticket creation and the ticket lifecycle (including leader
  approval/rejection of tickets and team ticket statistics)
- Ticket categories
- AI-assisted ticket assignment or matching (this spec only delivers the
  skill profile data such matching will consume)
- Notifications
- Dashboards and reporting

## Assumptions

- Authentication (email/password sign-in with sessions) is in scope for this
  feature: the system is greenfield, and every role check requires knowing
  who the caller is. No external identity provider is assumed.
- A user holds exactly one role at a time. Team Leader is a role, not a
  second membership; a Team Leader retains all Team Member capabilities for
  their own team (full member abilities arrive with the ticketing spec).
- Deactivating a team does not change its existing members' assignments or
  accounts; it only blocks new assignments and future ticket work for that
  team (ticket behavior is defined in a later spec).
- Deactivating a user does not delete their data or history; reactivation
  restores full prior access.
- Skill tags are free-form labels chosen by the member, guided by common
  examples (PHP, Java, .NET, QA, Database); no controlled vocabulary is
  enforced in this spec.
- There are 1–2 Super Admin accounts, created during initial system setup
  (bootstrap of the first Super Admin is an implementation concern for
  planning, not a user-facing capability of this spec).
- The administration and self-service screens are web-based; mobile-specific
  layouts are out of scope.
