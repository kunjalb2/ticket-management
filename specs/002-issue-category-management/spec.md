# Feature Specification: Issue Category Management

**Feature Branch**: `[002-issue-category-management]`

**Created**: 2026-10-30

**Status**: Draft

**Input**: User description: "Build Issue Category Management for the Ticket Management System (depends on 001-user-team-management). Super Admin can create, edit, deactivate issue categories (name, description). Each category has a boolean 'Needs Approval' flag. Categories are referenced by tickets (future spec) to decide whether a ticket routes to Team Leader approval or direct assignment. Deactivating a category must not break existing tickets referencing it (soft-delete / historical reference preserved). Success criteria: Super Admin creates at least 5 categories (e.g., Bug, Feature Request, Access Request, Infra Issue, Data Fix) with mixed Needs Approval settings, and the setting is retrievable by category ID for use in the ticket workflow."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Super Admin creates and edits issue categories (Priority: P1)

A Super Admin signs in and creates the issue categories the ticket system will
use (e.g., Bug, Feature Request, Access Request, Infra Issue, Data Fix). For
each category they set a name, an optional description, and the "Needs
Approval" flag — the setting that will later decide whether a ticket in that
category goes to Team Leader approval or is assigned directly. They can edit a
category's name, description, and flag at any time.

**Why this priority**: Categories are the routing backbone for the future
ticket workflow; without at least one category (with its approval flag) no
ticket can ever be created or routed. This alone satisfies the feature's core
success criterion.

**Independent Test**: Can be fully tested by signing in as a Super Admin,
creating five categories with mixed approval flags, editing one, and reading
back the approval setting by category ID. Delivers a usable category catalog
even if no other capability is built yet.

**Acceptance Scenarios**:

1. **Given** the Super Admin is signed in, **When** they create a category
   named "Bug" with a description and "Needs Approval" set to true, **Then**
   the category appears in the category list as active with that flag.
2. **Given** the Super Admin creates "Bug" (approval: true), "Feature
   Request" (approval: false), "Access Request" (approval: true), "Infra
   Issue" (approval: false), and "Data Fix" (approval: true), **When** they
   view the category list, **Then** all five appear as active with their
   correct approval flags and descriptions.
3. **Given** an active category exists named "Bug" with "Needs Approval"
   true, **When** the Super Admin edits it to set "Needs Approval" to false
   and changes its description, **Then** the saved category shows the new
   flag and description with its name unchanged.
4. **Given** a category already exists named "Bug", **When** the Super Admin
   creates another category named "bug", **Then** the system rejects the
   creation and explains the name is already in use (names are compared
   ignoring letter case and surrounding whitespace).
5. **Given** the Super Admin submits a category with an empty name, **When**
   they save, **Then** the system rejects the submission and explains a name
   is required.
6. **Given** a user who is NOT a Super Admin is signed in, **When** they
   attempt to create, edit, or deactivate a category, **Then** the system
   rejects the action and no change occurs.

---

### User Story 2 - Ticket workflow reads a category's approval setting (Priority: P1)

Before any ticket capability exists, the system exposes the approval setting
of a category so that the future ticket workflow can decide routing: given a
category ID, the system can be asked "does this category need approval?" and
answered reliably. Non-Super-Admin staff (e.g., Team Members) can view the
list of active categories so they will be able to pick one when raising a
ticket; the flag value itself is part of that view.

**Why this priority**: The whole point of the flag is that it is retrievable
for the ticket workflow. Creating categories (Story 1) without a reliable way
to read the setting back would not satisfy the success criterion.

**Independent Test**: Can be fully tested by retrieving a category by its ID
and verifying the returned approval flag matches what was saved — for both an
approval-required and a no-approval category.

**Acceptance Scenarios**:

1. **Given** an active category exists with "Needs Approval" true, **When**
   the approval setting is requested by that category's ID, **Then** the
   response identifies the category and reports that it needs approval.
2. **Given** an active category exists with "Needs Approval" false, **When**
   the approval setting is requested by that category's ID, **Then** the
   response identifies the category and reports that it does not need
   approval.
3. **Given** a signed-in Team Member or Team Leader, **When** they view the
   category list, **Then** they see all active categories with names and
   approval flags, and cannot create, edit, or deactivate any of them.
4. **Given** a category ID that does not exist, **When** the approval setting
   is requested for it, **Then** the system reports the category was not
   found.

---

### User Story 3 - Super Admin deactivates and reactivates categories without breaking history (Priority: P2)

A Super Admin deactivates a category that is no longer needed. The category is
hidden from selection for new tickets but is not erased: its record, flag, and
identity remain intact so that existing tickets referencing it keep working
and its history stays readable. A deactivated category can be reactivated
later; reactivating a name that was taken by another active category is
rejected by the same uniqueness rule as creation.

**Why this priority**: Protecting historical references matters from the first
deactivation onward, but it cannot occur until categories exist and can be
deactivated — the P1 stories stand alone as the MVP.

**Independent Test**: Can be fully tested by creating a category, simulating
an existing reference to it, deactivating it, verifying the reference still
resolves with the original flag, reactivating it, and verifying it is
selectable again.

**Acceptance Scenarios**:

1. **Given** an active category exists, **When** the Super Admin deactivates
   it, **Then** it is marked inactive and no longer appears in the list of
   categories available for selection.
2. **Given** a category has been deactivated after being referenced by
   existing tickets, **When** any part of the system looks up that category
   by its ID (e.g., to display a historical ticket's category or its approval
   flag), **Then** the lookup still resolves with the category's original
   name and approval flag.
3. **Given** a deactivated category exists, **When** the Super Admin
   reactivates it, **Then** it is active again and selectable for new
   tickets, retaining its name, description, and flag as last saved.
4. **Given** a deactivated category named "Bug" exists and an active category
   named "Data Fix" exists, **When** the Super Admin renames "Data Fix" to
   "Bug", **Then** the system rejects the rename and explains the name is
   already in use — deactivated categories still reserve their names.
5. **Given** a user who is NOT a Super Admin is signed in, **When** they
   attempt to deactivate or reactivate a category, **Then** the system
   rejects the action and no change occurs.

---

### Edge Cases

- What happens when a category is deactivated while tickets still reference
  it? Nothing about the tickets or the category record changes; the category
  simply stops being offered for new ticket selection, and lookups by ID
  continue to resolve (FR-008).
- What happens when the Super Admin tries to create a category whose name
  differs from an existing one only by case or surrounding whitespace? The
  system treats the names as the same and rejects the creation (FR-004).
- How does the system handle editing a category that is referenced by
  existing tickets? The edit applies to the category itself; referenced
  tickets continue to point to the same category ID and see the updated name,
  description, or flag thereafter.
- What happens when a ticket was created under a category whose "Needs
  Approval" flag is later flipped? The ticket workflow behavior for such
  in-flight tickets is defined by the future ticket spec, not here; this
  feature only guarantees the current flag value is always retrievable by
  category ID.
- What happens when a request is made for the approval setting of a
  nonexistent or invalid category ID? The system reports the category was not
  found; it never returns a default approval value for an unknown ID.
- How does the system handle a Super Admin renaming an active category while
  another Super Admin edits it at the same time? The last confirmed edit wins;
  both changes are saved against the same category and no duplicate is
  created.
- What happens when the Super Admin attempts to deactivate a category that is
  already deactivated? The system treats it as already inactive (idempotent);
  the category remains deactivated with no error, or the system explains it
  is already inactive.

## Requirements *(mandatory)*

### Functional Requirements

**Category lifecycle**

- **FR-001**: System MUST allow a Super Admin to create an issue category
  with a name (required), an optional description, and a "Needs Approval"
  boolean flag.
- **FR-002**: System MUST allow a Super Admin to edit a category's name,
  description, and "Needs Approval" flag.
- **FR-003**: System MUST allow a Super Admin to deactivate a category and to
  reactivate a previously deactivated one.
- **FR-004**: System MUST enforce unique category names, comparing names
  ignoring letter case and surrounding whitespace, across all categories
  including deactivated ones (deactivated categories reserve their names).

**Approval flag**

- **FR-005**: Every category MUST carry exactly one "Needs Approval" boolean
  value at all times, defaulted to false when the creator does not specify
  one.
- **FR-006**: System MUST make a category's "Needs Approval" value retrievable
  by category ID, so the ticket workflow can decide between Team Leader
  approval and direct assignment.
- **FR-007**: System MUST accept and return the flag explicitly (it MUST NOT
  conflate "flag absent" with "flag false" when saving or reading).

**Deactivation & history**

- **FR-008**: Deactivating a category MUST NOT delete the category record or
  sever any existing references to it: the record (including its approval
  flag and name) MUST remain resolvable by ID indefinitely.
- **FR-009**: Deactivated categories MUST NOT be offered for selection on new
  tickets; active categories MUST be.
- **FR-010**: System MUST reject re-creating a category whose name matches a
  deactivated category's name (superseded by reactivation of the original,
  not by creating a duplicate).

**Visibility & role enforcement**

- **FR-011**: System MUST allow any signed-in user to view the list of active
  categories (name, description, approval flag) — read-only.
- **FR-012**: System MUST enforce, on the server for every request, that only
  Super Admins can create, edit, deactivate, or reactivate categories.
  Requests from any other role MUST be rejected with no state change,
  regardless of what the client interface permits. Client-side restrictions
  MUST be treated as convenience only, never as the enforcement mechanism.
- **FR-013**: System MUST reject all category management requests from
  unauthenticated callers.

### Key Entities *(include if feature involves data)*

- **Issue Category**: A classification a ticket can belong to (e.g., Bug,
  Feature Request, Access Request, Infra Issue, Data Fix). Attributes: name
  (unique, case/whitespace-insensitive), description (optional), "Needs
  Approval" boolean flag, active status. Referenced by tickets (future spec)
  to decide whether a ticket routes to Team Leader approval or direct
  assignment; references survive deactivation (soft-deactivation, never
  deletion).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A Super Admin can create at least five categories — Bug,
  Feature Request, Access Request, Infra Issue, Data Fix — with mixed "Needs
  Approval" settings, end-to-end through the application interface in under 3
  minutes, with no direct database access at any step.
- **SC-002**: 100% of category approval-setting lookups by category ID return
  the exact flag value last saved for that category (verified for both an
  approval-required and a no-approval category).
- **SC-003**: A deactivated category referenced by existing tickets remains
  fully resolvable by ID — name and approval flag intact — in 100% of
  lookups, immediately after and indefinitely after deactivation.
- **SC-004**: 100% of category create/edit/deactivate/reactivate actions
  attempted by a signed-in non-Super-Admin (Team Leader, Team Member) are
  rejected with no change to any data.
- **SC-005**: A Super Admin can change a category's "Needs Approval" flag and
  the new value is visible to any reader of that category within one
  subsequent request.

## Out of Scope

The following are covered by separate future specifications and MUST NOT be
built as part of this feature:

- Ticket creation and the ticket lifecycle, including the actual
  approval/direct-assignment routing that consumes the flag (this spec only
  delivers categories and the retrievable approval setting)
- Per-ticket category history snapshots or category usage statistics
- Automatic category suggestion or classification (including AI-assisted;
  per constitution Principle VII any such feature is a separate spec)
- Deleting categories permanently — this feature only deactivates
- Notifications, dashboards, and reporting

## Assumptions

- The authentication and role model from 001-user-team-management (sign-in
  sessions; Super Admin, Team Leader, Team Member roles enforced server-side)
  is already in place and is reused here; this feature adds no new roles.
- "Deactivate" is a soft state change: the category record is kept and its
  ID remains a stable historical reference; hard deletion is not offered.
- Category names are unique but short free-text labels; no hierarchical
  (parent/child) categories and no per-team category scoping are needed now.
- New categories are created active; "Needs Approval" defaults to false when
  not specified at creation.
- Deactivated categories reserve their names so that reactivation — rather
  than duplicate creation — is the way to bring a name back.
- The Super Admin maintains categories; staff (Team Leaders, Team Members)
  only need read access to the active list at this stage, since ticket
  creation arrives in a later spec.
