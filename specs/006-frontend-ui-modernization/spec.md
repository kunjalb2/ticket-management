# Feature Specification: Frontend UI/UX Modernization

**Feature Branch**: `006-frontend-ui-modernization`

**Created**: 2026-11-01

**Status**: Draft

**Input**: User description: "Modernize the frontend UI/UX of the Ticket Management System to 2026 standards. Presentation-layer rework only; backend/API unchanged. Covers: refresh-safe per-view URL routes including detail routes; modal-or-dedicated-route create/edit flows for ALL entities replacing inline stacked forms; a modern consistent design system across all pages; redesigned role-aware dashboard with charts and a Needs Attention section; numeric formatting fixes; list views with pagination, sticky headers, grouped filter bar; toast notifications for all entity actions; accessibility hardening for modals, focus states, and ARIA labels."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Bookmarkable, Refresh-Safe Views (Priority: P1)

A user navigates the application using real URLs instead of in-memory tabs.
Every primary view — Dashboard, Tickets, Approvals, Teams, Users, Categories,
Team Roster, and Skill Profile, plus the detail view of each entity — lives at
its own address (e.g. `/dashboard`, `/tickets`, `/tickets/42`, `/approvals`,
`/teams`, `/teams/5`, `/users`, `/users/12`, `/categories`, `/categories/3`).
Pressing browser refresh, using back/forward buttons, or pasting a link into a
new browser tab lands the user on exactly the view they left, provided their
session is still valid.

**Why this priority**: Loss of position on refresh is a fundamental usability
defect affecting every user every day; it also breaks link sharing between
colleagues (e.g. an approver sharing a link to a pending ticket). It is the
structural foundation the other stories build on.

**Independent Test**: Log in, navigate to any view (including a specific
entity's detail view), refresh the browser, and verify the same view reappears
with its data; paste the URL into a new tab and verify it opens the same view.

**Acceptance Scenarios**:

1. **Given** an authenticated user viewing ticket 42's detail page, **When**
   they refresh the browser, **Then** the ticket 42 detail page is shown again
   (not the dashboard or a default tab).
2. **Given** an authenticated user on `/teams/5`, **When** they paste that URL
   into a new browser tab, **Then** the team 5 detail page loads directly.
3. **Given** a user on the Tickets list, **When** they use the browser back
   button after visiting a ticket detail page, **Then** they return to the
   Tickets list.
4. **Given** a user whose role cannot access administration views, **When**
   they open a URL for a forbidden view (e.g. `/users`), **Then** they see an
   access-denied state or are redirected to a view they may use — never an
   admin screen.
5. **Given** a user who opens a URL for a non-existent entity
   (e.g. `/tickets/99999`), **Then** the system shows a clear "not found"
   state with a path back to the list, not a blank screen or a crash.

---

### User Story 2 - Dedicated Create/Edit Flows for Every Entity (Priority: P1)

Creating or editing any entity — tickets, teams, users, and categories alike —
happens in a clearly separated surface, never as a form permanently stacked
above or inside its list view. A labeled primary action (e.g. "New Ticket",
"New Team", "New User", "New Category") opens either a modal dialog (for
quick, single-step forms) or a dedicated route (for forms that are
multi-step, have many fields, or are expected to grow). Editing follows the
same rule from the list row or the entity's detail page. List views are
reserved for browsing, filtering, and bulk actions.

**Why this priority**: The permanently-rendered inline forms are the single
largest usability complaint across all entity pages — users must scroll past
a tall form every time they merely want to look at the list. It applies to
every entity, so fixing it is as fundamental as routing itself.

**Independent Test**: Open each list view (Tickets, Teams, Users, Categories,
Approvals queue) and verify no create/edit form is permanently visible; click
each "New …" action and verify a modal or dedicated page opens; perform an
edit from a row/detail page and verify the same rule holds.

**Acceptance Scenarios**:

1. **Given** a Super Admin on the Teams list, **When** the page loads, **Then**
   no create/edit form is visible on the page; only a "New Team" action and
   the list are shown.
2. **Given** a Super Admin clicking "New Team", **When** the create surface
   opens, **Then** it is a modal dialog or a dedicated page — and it can be
   dismissed/closed without affecting the list beneath.
3. **Given** a user creating a ticket, **When** they submit the form in the
   modal or dedicated route, **Then** the list shows the new ticket and the
   create surface closes.
4. **Given** a user editing a category from its row or detail page, **When**
   they open the edit surface, **Then** it follows the same modal-or-route
   rule and never renders inline within the table row itself.
5. **Given** any entity whose form later grows complex (many fields or
   steps), **When** the create action is used, **Then** the form can live on
   its own dedicated route (e.g. `/teams/new`, `/users/new`,
   `/categories/new`, `/tickets/new`) instead of a modal.

---

### User Story 3 - Trustworthy Number Formatting Everywhere (Priority: P2)

Every numeric value shown anywhere in the application is correctly formatted
for human reading. Averages (such as "Avg completion (hours)") are rounded to
at most 1–2 decimal places rather than displayed as raw long floating-point
values (e.g. `0.0014814814814814814` becomes `0` or `0.00` as appropriate).
Empty or undefined metrics display an explicit placeholder ("—") rather than
`0`, `NaN`, `undefined`, or blank. The same discipline applies to every
decimal, average, percentage, and count across all pages.

**Why this priority**: Unformatted raw floats are a visible correctness bug
that undermines trust in every statistic shown; it is cheap to fix but must
land before or with the dashboard redesign that surfaces more numbers.

**Independent Test**: Visit the dashboard (all roles) and every list/detail
page; verify no raw unrounded floating-point digits appear anywhere, and
empty metrics display "—".

**Acceptance Scenarios**:

1. **Given** a team whose average completion time is a small fractional
   number of hours, **When** the dashboard renders, **Then** the value is
   displayed rounded to at most 2 decimal places.
2. **Given** a member with no completed tickets (undefined average), **When**
   the dashboard renders, **Then** the average cell shows "—".
3. **Given** any numeric statistic anywhere in the app, **When** displayed,
   **Then** it never shows raw floating-point noise, `NaN`, `Infinity`,
   `undefined`, or `null`.

---

### User Story 4 - Role-Aware Dashboard as the Primary Landing Experience (Priority: P2)

The dashboard is redesigned as the system's front door and adapts to the
signed-in user's role:

- **Super Admin** sees organization-wide status KPIs, pending approvals,
  per-team ticket distribution, and support-member workload.
- **Team Leader** sees their team's queue status, raised tickets, pending
  approvals awaiting their decision, and their recent decisions.
- **Support Team member** sees their assigned workload by status and
  priority.
- **Member** sees their own tickets, their status counts, awaiting items,
  and recent activity relevant to them.

All KPI figures are visually distinct: color-coded by meaning (open = blue,
on-hold = amber, done = green, rejected = red, and similar for other
statuses), each with a relevant icon, a large numeral, and a short label —
not identical plain boxes. The dashboard includes visual charts (e.g. bar,
pie, or donut) for team-wise ticket distribution and status breakdown where
the role's data supports it, and a prominent "Needs Attention" section at
the top for the relevant role (e.g. pending approvals for Super Admin/Team
Leader, critical open tickets for Support, awaiting items for Member). Cards
and charts reflow cleanly on tablet and mobile widths. Every number shown
follows the formatting rules of User Story 3, and KPI tiles never contradict
the detail tables beneath them.

**Why this priority**: The dashboard is the first screen every user sees;
its current generic table-dump presentation wastes the system's most
valuable screen. It depends on Stories 1 (it is a routed view) and 3
(correct numbers) but is independent of the cosmetic and list-ergonomics
work.

**Independent Test**: Sign in as one user of each role, land on
`/dashboard`, and verify: color-coded iconed KPI tiles, at least one chart
where role data supports it, a role-relevant "Needs Attention" section,
numbers matching the underlying tables, and clean reflow at tablet/mobile
widths.

**Acceptance Scenarios**:

1. **Given** a Super Admin signing in, **When** the dashboard loads, **Then**
   organization-wide KPI tiles are color-coded with icons and large
   numerals, a team-wise distribution chart is visible, and pending
   approvals appear in a prominent "Needs Attention" section.
2. **Given** a Team Leader signing in, **When** the dashboard loads, **Then**
   they see their team's queue status and pending approvals awaiting their
   decision — not organization-wide statistics.
3. **Given** a Support member signing in, **When** the dashboard loads,
   **Then** they see their workload broken down by status and priority with
   critical open work surfaced for attention.
4. **Given** a Member signing in, **When** the dashboard loads, **Then** they
   see their own tickets, status counts, and recent activity — not other
   users' data.
5. **Given** a KPI tile showing "12 open", **When** the status table beneath
   is compared, **Then** both show the same count.
6. **Given** a tablet- or mobile-width viewport, **When** the dashboard
   renders, **Then** cards and charts reflow into a single readable column
   without horizontal scrolling or clipped content.

---

### User Story 5 - Consistent Modern Design System Across All Pages (Priority: P3)

Every page — Dashboard, Tickets, Approvals, Teams, Users, Categories, Roster,
Skill Profile, and all detail views — shares one modern visual language: a
consistent spacing and typography scale; color-coded status and priority
badges with icons; a clear elevation/shadow hierarchy distinguishing cards
from page background; consistent button styles for primary, secondary, and
dangerous actions; informative empty states (icon/illustration, short
message, and a suggested next action); and loading skeletons for data still
being fetched. No page retains the old plain-bordered-boxes look.

**Why this priority**: High perceived value but purely presentational; the
app is fully usable without it, so it ranks below the structural and
correctness stories. It is a cross-cutting pass best done after structure
(routes/forms) is stable.

**Independent Test**: Walk through every page and verify consistent badges,
buttons, spacing, empty states, and loading skeletons; trigger a slow load
and verify a skeleton appears rather than a blank region.

**Acceptance Scenarios**:

1. **Given** any list page while its data is loading, **When** the fetch is
   in flight, **Then** skeleton placeholders shaped like the content are
   shown instead of a blank area or a jarring layout jump.
2. **Given** a list with zero items, **When** it renders, **Then** an empty
   state with a short message and a suggested action (e.g. "New Team") is
   displayed instead of an empty table shell.
3. **Given** tickets with different statuses and priorities, **When** they
   appear in any list or detail view, **Then** each status/priority uses the
   same color-coded badge with an icon everywhere it appears.
4. **Given** any two pages side by side, **When** compared, **Then** buttons,
   spacing, headings, and card elevation follow one consistent scale.

---

### User Story 6 - List View Ergonomics: Pagination, Sticky Headers, Grouped Filters (Priority: P3)

All list/table views (Tickets, Teams, Users, Categories, Approvals queue)
support pagination for large result sets, keep their header row visible
while scrolling, and collapse gracefully on small screens instead of
requiring horizontal scrolling through squashed columns. All existing ticket
filters (search, status, priority, category, assignee, team, date range) and
sort options are preserved but presented in a cleaner, grouped filter bar —
e.g. a collapsible "Filters" panel — rather than a dense single row; other
entity lists adopt the same grouped filter pattern wherever they offer more
than a basic search.

**Why this priority**: Comfort and scalability rather than correctness;
valuable once the data volume grows, but nothing is blocked without it.

**Independent Test**: Load a list with more rows than fit on one screen,
verify pagination controls, scroll and verify the header stays visible,
narrow the viewport and verify the table collapses sensibly, and exercise
every existing ticket filter and sort option through the new filter bar.

**Acceptance Scenarios**:

1. **Given** a ticket list with more items than one page, **When** the user
   pages to the next page, **Then** the next set of rows is shown without
   losing the active filters.
2. **Given** a long list, **When** the user scrolls, **Then** the column
   header row remains visible.
3. **Given** the Tickets page, **When** the user opens the grouped filter
   panel, **Then** all existing filters (search, status, priority,
   category, assignee, team, date range) and sort options are still
   available and functional.
4. **Given** a tablet/mobile viewport, **When** a list renders, **Then** the
   table adapts (e.g. condensed or card-style rows) without unbounded
   horizontal scrolling.
5. **Given** a deep link or refresh while filters are active, **When** the
   list reloads, **Then** the active filters and page are preserved where
   they are part of the URL.

---

### User Story 7 - Visible Feedback for Every Action (Priority: P3)

Every successful or failed user action produces an immediate, unobtrusive
notification (toast/snackbar): ticket created, approved, rejected, assigned,
commented on, or status-changed; team created or edited; user created,
edited, or role-changed; category created, edited, or approval-flag
changed. Failures surface a readable error message rather than failing
silently.

**Why this priority**: Quality-of-life polish; the system currently works
but leaves users guessing whether an action succeeded. Low risk, best
applied once the new flows (Story 2) exist to hook into.

**Independent Test**: Perform each listed action for each entity and verify
a toast appears on success; force a failure (e.g. invalid input) and verify
an error toast appears.

**Acceptance Scenarios**:

1. **Given** a Team Leader approving a ticket, **When** the action
   succeeds, **Then** a success toast confirms it.
2. **Given** an admin creating a category, **When** the action succeeds,
   **Then** a success toast confirms it.
3. **Given** a form submission that the server rejects, **When** the error
   returns, **Then** an error toast (or inline error, or both) explains the
   failure instead of silent inaction.
4. **Given** any toast, **When** it is displayed, **Then** it auto-dismisses
   after a reasonable time and does not block the underlying page.

---

### User Story 8 - Accessibility Hardening for Modals, Forms, and Badges (Priority: P3)

All modals and forms in the application — for every entity, not only
tickets — are keyboard-navigable: focus moves into the modal when it opens,
is trapped inside while it is open, and returns to the triggering element on
close; Escape closes the modal. Focus states are clearly visible throughout
keyboard navigation. Icon-only buttons and status/priority badges carry
proper accessible labels (ARIA) so screen-reader users can act and
understand.

**Why this priority**: Mandatory for inclusive use and for the modals
introduced in Story 2, but it refines those flows rather than enabling
them; it lands as a hardening pass over the completed surfaces.

**Independent Test**: Using only the keyboard, open any modal, navigate all
its controls, submit, and close with Escape; verify focus is always visible
and confined to the modal; inspect icon-only buttons and badges for
accessible labels.

**Acceptance Scenarios**:

1. **Given** any modal open, **When** the user presses Tab repeatedly,
   **Then** focus cycles only among the modal's controls and is visibly
   indicated at each stop.
2. **Given** any modal open, **When** the user presses Escape, **Then** the
   modal closes and focus returns to the element that opened it.
3. **Given** an icon-only action button (e.g. row edit), **When** read by a
   screen reader or hovered, **Then** its purpose is announced/available
   via an accessible label.
4. **Given** a color-coded status badge, **When** read by a screen reader,
   **Then** the status name is announced — color alone never carries the
   meaning.

---

### Edge Cases

- What happens when a deep link targets an entity the user lacks permission
  to see (e.g. a Member opening `/users/12`)? → Access-denied state or
  redirect; no data leak.
- What happens when a deep link targets a deleted or non-existent entity?
  → Clear "not found" state with navigation back to the list.
- What happens when the session expires while the user is mid-view and they
  refresh? → The login screen appears; after re-authenticating the user
  lands on their default view (re-entering the exact prior view is not
  required).
- What happens when a modal's submit fails mid-way (server error)? → The
  modal stays open, the user's input is preserved, and an error message is
  shown.
- What happens when charts have no data (new deployment, no tickets)? →
  Charts degrade to an empty-state message rather than rendering empty
  axes or NaN labels.
- What happens when the user is on the last page of a paginated list and
  the last item on it is deleted? → The system shows the nearest valid page
  rather than an empty out-of-range page.
- What happens when a user resizes mid-session between desktop and mobile
  widths? → Layouts reflow without losing the current view or data.

## Requirements *(mandatory)*

### Functional Requirements

**Routing & navigation**

- **FR-001**: The system MUST give every primary application view its own
  URL path — at minimum Dashboard, Tickets, Approvals, Teams, Users,
  Categories, Team Roster, and Skill Profile — reachable directly, refresh-
  safe, and usable with browser back/forward.
- **FR-002**: The system MUST provide a detail URL for every entity type
  (ticket, team, user, category), of the form
  `/tickets/:id`, `/teams/:id`, `/users/:id`, `/categories/:id`.
- **FR-003**: The system MUST preserve the current view across browser
  refresh and across opening the same URL in a new tab, for any view the
  user's role is allowed to see.
- **FR-004**: The system MUST restrict routed views by role: a URL for a
  view the role may not access MUST show an access-denied state or
  redirect to an allowed view, without rendering the forbidden view's
  content.
- **FR-005**: The system MUST display a clear "not found" state when a URL
  references a non-existent entity, with a way back to the relevant list.
- **FR-006**: The system MUST preserve active list filters and pagination
  page in the URL where they define the list's state, so refreshing
  restores them.

**Create/edit flows**

- **FR-007**: Each list view (Tickets, Teams, Users, Categories, Approvals
  queue) MUST NOT permanently render any create or edit form on the same
  page as the list.
- **FR-008**: Each entity type MUST expose a clearly labeled primary create
  action ("New Ticket", "New Team", "New User", "New Category") that opens
  a modal dialog for quick single-step forms.
- **FR-009**: Entity forms that are multi-step, have many fields, or are
  expected to grow MUST use a dedicated route (e.g. `/tickets/new`,
  `/teams/new`, `/users/new`, `/categories/new`) instead of a modal.
- **FR-010**: Editing any entity MUST open a modal (simple edit) or a
  dedicated detail/edit route, and MUST NOT embed edit controls inline in
  a table row or stack them above the list.
- **FR-011**: After a successful create or edit, the system MUST close the
  modal (or navigate from the dedicated form route) and reflect the change
  in the list/detail view without a manual full-page reload.

**Number formatting**

- **FR-012**: The system MUST round every displayed average/decimal value
  to at most 2 decimal places (1 where it is sufficient and stable), in
  every role's dashboard and every list/detail view.
- **FR-013**: The system MUST display "—" for empty or undefined numeric
  metrics, and MUST never render `NaN`, `Infinity`, `undefined`, `null`, or
  raw unrounded floating-point noise anywhere in the UI.

**Dashboard**

- **FR-014**: The dashboard MUST be the landing view after sign-in for all
  roles, at its own URL.
- **FR-015**: The dashboard MUST render KPI tiles that are visually
  distinct and color-coded by meaning (e.g. open = blue, on-hold = amber,
  done = green, rejected = red), each with an icon, a large numeral, and a
  short label.
- **FR-016**: The dashboard MUST present visual charts (bar/pie/donut) for
  team-wise ticket distribution and status breakdown for roles whose
  available data supports them, and MUST degrade to an empty-state message
  when there is no chartable data.
- **FR-017**: The dashboard MUST include a prominent "Needs Attention"
  section tailored to the role (Super Admin: pending approvals; Team
  Leader: approvals awaiting decision; Support: critical open tickets;
  Member: awaiting items), positioned prominently at the top.
- **FR-018**: Dashboard content MUST adapt to the signed-in role: Super
  Admin (org-wide stats, approvals, team stats, workload), Team Leader
  (team queue, raised tickets, pending approvals, decision history),
  Support (assigned workload by status and priority), Member (own tickets,
  status counts, awaiting items, recent activity).
- **FR-019**: KPI figures MUST match the detail tables/sections beneath
  them; the system MUST NOT show contradictory counts on the same page.
- **FR-020**: Dashboard cards and charts MUST reflow cleanly at tablet and
  mobile widths without horizontal scrolling or clipped content.

**Design system**

- **FR-021**: All pages MUST share a single consistent design language:
  spacing scale, typography scale, button styles (primary/secondary/
  destructive), and card elevation hierarchy.
- **FR-022**: Status and priority values MUST be displayed as color-coded
  badges with icons, identical in style everywhere they appear.
- **FR-023**: Every list and data view MUST show loading skeletons while
  its data is being fetched, and an informative empty state (message plus
  suggested action) when it has no data.

**Lists**

- **FR-024**: All list views MUST support pagination when results exceed a
  single page, preserving active filters across page changes.
- **FR-025**: All list views MUST keep their header row visible while
  scrolling.
- **FR-026**: All list views MUST adapt responsively to smaller viewports
  (condensed or card-style rows) instead of unbounded horizontal
  scrolling.
- **FR-027**: All existing ticket filters (search, status, priority,
  category, assignee, team, date range) and sort options MUST remain
  functional, presented in a grouped collapsible filter bar; other entity
  lists with more than basic search MUST adopt the same grouped pattern.
- **FR-028**: The Approvals queue MUST remain a browse/act list (approve,
  reject) with no permanently rendered forms, per FR-007.

**Feedback**

- **FR-029**: The system MUST show a toast/snackbar notification on success
  or failure for: ticket created/approved/rejected/assigned/commented/
  status-changed; team created/edited; user created/edited/role-changed;
  category created/edited/approval-flag-changed.
- **FR-030**: Toasts MUST auto-dismiss after a reasonable duration and MUST
  NOT block interaction with the page.

**Accessibility**

- **FR-031**: All modals MUST trap keyboard focus while open, return focus
  to the triggering element on close, and close on Escape.
- **FR-032**: Focus indicators MUST be visible throughout keyboard
  navigation on every page.
- **FR-033**: Icon-only buttons and status/priority badges MUST carry
  accessible labels (ARIA); color MUST never be the sole carrier of status
  meaning.

**Constraints**

- **FR-034**: This feature MUST NOT change any backend endpoint, data
  model, business rule, approval logic, or AI assignment behavior; all
  data shown MUST come from the existing API contract. Where the existing
  data does not support a presentation element (e.g. period-over-period
  trends), the element MUST be omitted rather than the contract extended.

### Key Entities *(include if feature involves data)*

This is a presentation-layer feature; no new persistent data is introduced.
The feature consumes existing entities — Users (with roles), Teams,
Categories, Tickets (with status, priority, history), and dashboard
summaries per role — and adds no fields to any of them. New non-persisted
concepts: **Routes** (addressable view locations, including entity detail
and dedicated create/edit routes) and **UI state encoded in URLs** (active
filters, pagination page).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A user can refresh the browser while on any entity detail URL
  (e.g. a ticket, team, user, or category detail page) and land back on
  that exact page 100% of the time within a valid session; the same holds
  for all six main sections plus Roster and Skill Profile.
- **SC-002**: Zero list views in the application permanently render a
  create or edit form; every entity's create/edit is reachable in at most
  one click from its list via a modal or dedicated route.
- **SC-003**: Zero raw unrounded floating-point numbers, `NaN`, or
  `undefined` values are displayed anywhere in the UI; empty numeric
  metrics render "—" consistently.
- **SC-004**: Each of the four roles sees a purpose-built dashboard with
  color-coded iconed KPI tiles, a role-relevant "Needs Attention" section,
  and at least one chart where their data supports one; KPI tiles and
  detail tables never contradict each other on the same page.
- **SC-005**: All listed entity actions (tickets, teams, users, categories)
  produce a visible toast notification within 1 second of completion, on
  success and on failure.
- **SC-006**: Every modal can be fully operated (open, navigate, submit,
  close) using only the keyboard, and all icon-only controls expose
  accessible labels.
- **SC-007**: Lists with more rows than fit on one screen are paginated,
  keep headers visible while scrolling, and remain usable at tablet
  widths without horizontal scrolling.

## Assumptions

- The backend/API, data model, business rules, approval logic, and AI
  assignment behavior are frozen as delivered by features 001–005; all
  presentation data comes from the existing API contract.
- The existing dashboard API provides per-role status counts, team stats,
  member workload, pending queue, and activity data — sufficient for KPI
  tiles, charts, and "Needs Attention" sections. It provides no
  historical/period-comparison data, so "vs. last period" trend indicators
  are omitted unless derivable purely from data already returned; they
  MUST NOT motivate a backend change.
- Tickets carry priority but no due-date field, so "overdue" items in
  "Needs Attention" are interpreted as critical/high-priority open tickets.
- Team Roster and Skill Profile views are included in the routing
  requirement (they are primary views under the project constitution) even
  though the request lists six sections; they get their own URLs too.
- With all current entity forms being short and single-step, modals are
  the default create/edit surface today; dedicated create routes are part
  of the established pattern and are used the moment any form is or
  becomes multi-step/complex.
- Session handling, login, and role permissions are unchanged; only their
  presentation surfaces (e.g. post-login landing view) are affected.
- Existing component tests are updated in place; behavior they covered
  (filters, sorts, permissions) is preserved even though its presentation
  changes.
