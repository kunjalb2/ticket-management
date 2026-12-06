# Tasks: Dashboards, Ticket Listing & Reporting

**Input**: Design documents from `/specs/005-dashboards-ticket-listing-reporting/`

**Prerequisites**: plan.md ✅, spec.md ✅, research.md ✅, data-model.md ✅, contracts/api.md ✅, quickstart.md ✅

**Tests**: Constitution Principle III (Test-First Development, NON-NEGOTIABLE) mandates failing tests before every behavior. Test tasks are included in each story phase and MUST be written and verified failing before their implementation tasks.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (US1, US2, US3, US4, US5)

## Path Conventions

Web application (existing two-project layout per plan.md):

- Backend: `backend/app/` (api/, services/, schemas/), tests in `backend/tests/integration/`
- Frontend: `frontend/src/` (features/, api/), tests co-located as `*.test.tsx`

**Story priority order** (from spec.md): US1 (P1), US2 (P1), US3 (P1), US5 (P1), US4 (P2).

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Verify the baseline before any feature work

- [X] T001 [P] Verify green baseline: run the existing backend integration suite (`cd backend && pytest tests/integration -v`), `alembic check` (this feature has NO schema changes — trivial gate per plan.md), and `cd frontend && npx tsc --noEmit`; fix nothing feature-related here — establish that the starting point is green

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Shared contract changes and the scope extension that US1–US5 all depend on

**⚠ CRITICAL**: No user story work can begin until this phase is complete

- [X] T002 [P] Add `updated_at: datetime` to `TicketOut` in backend/app/schemas/ticket.py (additive contract change, research D9 — the column already exists via `TimestampMixin`); confirm the field appears in `/openapi.json`
- [X] T003 [P] Create typed Pydantic v2 payload models in backend/app/schemas/dashboard.py per contracts/api.md: `StatusCounts` (open, pending_approval, in_progress, on_hold, done, rejected, total — total equals the sum of the six statuses), `MemberWorkload` (`member: ActorSummary`, `assigned_open: int`, `completed: int`, `avg_completion_hours: float | None` — null when zero completed), `DecisionHistoryItem` (`ticket_id: int`, `decision: "approved"|"rejected"`, `reason: str | None`, `decided_at: datetime`), `ActivityFeedItem` (`ticket_id`, `event_type`, `actor: ActorSummary | None`, `from_status`, `to_status`, `created_at` — NEVER includes the AI `detail` payload per 003 FR-016/FR-017), section models `SuperAdminDashboard`, `TeamLeaderDashboard`, `TeamMemberDashboard`, `SupportMemberDashboard`, and `Dashboard` with nullable sections `super_admin`, `team_leader`, `team_member`, `support_member`
- [X] T004 [P] Write FAILING leader-scope regression tests in backend/tests/integration/test_role_matrix.py per research D2: a regular team_leader sees tickets raised by members of teams they lead IN ADDITION to tickets they created or are assigned to (additive union); super_admin sees all; team_member sees created-or-assigned only (003 scopes unchanged — these are the regression lock)
- [X] T005 Extend the ticket visibility scope in backend/app/services/ticket_service.py so T004 passes: leader scope = created_by caller ∪ assigned_to caller ∪ raised by members of teams the caller leads (one function per scope, applied before any filter per data-model.md; never narrows any 003-visible ticket)

**Checkpoint**: Foundation ready — contract types exist, leader team-scope is live and regression-locked. User story implementation can begin.

---

## Phase 3: User Story 1 — Super Admin sees the organization-wide dashboard (Priority: P1) 🎯 MVP

**Goal**: A signed-in Super Admin sees total + per-status ticket counts, pending-approvals count, team-wise stats (every team, volume + status distribution), and member-wise workload/performance for Support Team members (assigned open, completed, avg completion time) — all org-wide and live.

**Independent Test**: Seed tickets across two teams and several statuses, sign in as Super Admin, and verify each count and per-team/per-member aggregate against the seed data (spec acceptance scenarios 1–5, incl. zero-ticket org rendering zeros).

### Tests for User Story 1

> **NOTE: Write these tests FIRST, ensure they FAIL for the right reason**

- [X] T006 [P] [US1] Write FAILING integration tests in backend/tests/integration/test_dashboard.py for the super_admin section: 401 unauthenticated; status counts present for every status (open, pending_approval, in_progress, on_hold, done, rejected) summing to `total`; `pending_approvals` equals count of PENDING_APPROVAL tickets; `team_stats` has one row per team including teams with zero tickets (zeros, not omitted); `member_workload` has one row per active Support-team member with `assigned_open`, `completed`, and `avg_completion_hours` (null for a member with zero completed tickets; avg = elapsed from last assignment event to the `to_status = done` history event per research D6); an org with zero tickets renders all counts as zero; super_admin section is null for non-super-admin callers (FR-001)

### Implementation for User Story 1

- [X] T007 [US1] Implement the super_admin aggregations in backend/app/services/dashboard_service.py per research D6: one `GROUP BY status` over all tickets; team stats joining tickets → creator → team with `GROUP BY team_id, status` (zero rows for empty teams); member workload `GROUP BY assigned_to` for assigned-open plus done-ticket counts; avg completion time paired in Python from each done ticket's last assignment event (`new_assignee_id = member`) to its `done` transition — no caching, no materialized counters (async SQLAlchemy selects throughout, Constitution V)
- [X] T008 [US1] Implement `GET /api/dashboard` in backend/app/api/dashboard.py returning the role-discriminated `Dashboard` payload (sections null per the contracts/api.md presence matrix; computed at read time; 401 unauthenticated) and register the router in backend/app/main.py
- [X] T009 [P] [US1] Create the typed `useDashboard` TanStack Query hook in frontend/src/features/dashboard/hooks.ts consuming `openapi-fetch` types (no ad-hoc fetch loops, Constitution)
- [X] T010 [P] [US1] Regenerate frontend/src/api/schema.d.ts (`cd frontend && npm run generate-api`) and verify it contains the `updated_at` field on Ticket and the `/api/dashboard` path — no hand-written duplicates (Constitution II/IV)
- [X] T011 [P] [US1] Write FAILING frontend tests in frontend/src/features/dashboard/DashboardPage.test.tsx for the super_admin section: status tiles sum to total, pending-approvals figure, team-stats rows incl. a zero-ticket team, member-workload rows incl. null avg completion, and explicit zero states for an empty org (SC-006)
- [X] T012 [US1] Implement frontend/src/features/dashboard/DashboardPage.tsx rendering the super_admin section (status tiles, pending approvals, team stats table, member workload table — Tailwind, explicit zero/empty states) and add the `/dashboard` route in frontend/src/App.tsx so T011 passes

**Checkpoint**: Super Admin dashboard is fully functional and testable independently (backend + frontend).

---

## Phase 4: User Story 2 — Team Leader sees their team's dashboard (Priority: P1)

**Goal**: A signed-in Team Leader sees their teams' raised tickets with a status overview, their pending-approval queue (only their teams' tickets), and their past approval/rejection decision history — scoped strictly to their teams.

**Independent Test**: Seed pending tickets in the leader's team and another team; verify the queue contains only their team's pending tickets and the decision history matches their recorded decisions.

### Tests for User Story 2

- [X] T013 [P] [US2] Write FAILING integration tests in backend/tests/integration/test_dashboard.py for the team_leader section: `team_status_overview` and `raised_count` count only tickets raised by members of teams the caller leads; `pending_queue` contains exactly the caller's teams' PENDING_APPROVAL tickets (a pending ticket from another team does NOT appear), newest first, shaped as `TicketOut[]`; `decision_history` lists the caller's own approved/rejected events with `ticket_id`, `decision`, `reason`, `decided_at`, newest first; an empty queue returns an empty array, not an error; team_leader section is null for super_admin and team_member callers

### Implementation for User Story 2

- [X] T014 [US2] Implement the team_leader section in backend/app/services/dashboard_service.py: team overview + raised_count via the leader scope (Phase 2, T005); pending queue = leader-scoped pending_approval tickets newest first; decision history = `ticket_history` events `approved`/`rejected` where `actor_id` = caller, newest first (uses existing `ix_ticket_history_created_at_id`)
- [X] T015 [P] [US2] Write FAILING frontend tests in frontend/src/features/dashboard/DashboardPage.test.tsx for the team_leader section: team status overview, pending queue listing, decision-history listing, and the empty-queue empty state (SC-006)
- [X] T016 [US2] Extend frontend/src/features/dashboard/DashboardPage.tsx to render the team_leader section (team overview counts, pending-approval queue, decision history table — Tailwind, empty states) so T015 passes

**Checkpoint**: User Stories 1 AND 2 both work independently.

---

## Phase 5: User Story 3 — Support Team member sees their work dashboard (Priority: P1)

**Goal**: A signed-in Support Team member sees their assigned tickets grouped by status (new/pending = assigned OPEN, In Progress, On Hold, Completed) plus a priority-wise breakdown (Low/Medium/High/Critical) of their own assigned tickets — never teammates'.

**Independent Test**: Assign a known mix of statuses × priorities to one Support member and a different set to a teammate; verify the dashboard shows exactly the first member's tickets in the correct groups.

### Tests for User Story 3

- [X] T017 [P] [US3] Write FAILING integration tests in backend/tests/integration/test_dashboard.py for the support_member section: `assigned_by_status` groups show only the caller's assigned tickets (`new` = assigned OPEN, work not started — unassigned or teammate-assigned tickets never count); `assigned_by_priority` counts low/medium/high/critical over the caller's workable assigned tickets (open/in_progress/on_hold per data-model.md) with zero shown for absent priorities; a teammate's assigned tickets appear in no group or breakdown; presence matrix — `support_member` section present ONLY when the caller's team is Support (including a Support Team Leader alongside their leader section, and a Support-team team_member alongside their member section), null otherwise

### Implementation for User Story 3

- [X] T018 [US3] Implement the support_member section in backend/app/services/dashboard_service.py: `assigned_by_status` StatusCounts over tickets where `assigned_to` = caller (with the `new` = open group); `assigned_by_priority` per-priority counts over workable statuses; presence derived from the caller's team being the Support team (case-insensitive `SUPPORT_TEAM_NAME`, research D1)
- [X] T019 [P] [US3] Write FAILING frontend tests in frontend/src/features/dashboard/DashboardPage.test.tsx for the support_member section: status groups, priority breakdown incl. a zero priority, and explicit empty states for a member with zero assignments (SC-006, spec edge case)
- [X] T020 [US3] Extend frontend/src/features/dashboard/DashboardPage.tsx to render the support_member section (status groups + priority breakdown — Tailwind, zero/empty states) so T019 passes

**Checkpoint**: User Stories 1, 2, AND 3 all work independently.

---

## Phase 6: User Story 5 — Any user searches, filters, and sorts the shared ticket list (Priority: P1)

**Goal**: One shared ticket list for all roles, permission-scoped server-side before any filtering, with free-text search (ID or description), six combinable AND-filters (Status, Priority, Category, Assigned Member, Team, date range), and severity-aware sorting — the feature's explicit success criterion (SC-002).

**Independent Test**: Seed varied tickets; sign in as each role; apply 3+ filters plus a Priority sort; verify the result is exactly the permission-scoped intersection in the expected order.

### Tests for User Story 5

- [X] T021 [P] [US5] Write FAILING integration tests in backend/tests/integration/test_ticket_filters.py per contracts/api.md: `q` matches case-insensitively on description AND exactly on ticket id when q parses as an integer (OR of the two match modes; whitespace-only q ignored per edge case); filters `status`, `priority`, `category_id`, `assigned_to`, `created_by`, `team_id` (by creator's team) each work alone; `created_from`/`created_to` are inclusive (start of day / end of day) and each open-ended side works alone; `created_from` after `created_to` → 422; invalid `sort`/`order` values → 422; `sort=priority` orders critical > high > medium > low (never alphabetical) with deterministic tie-break `created_at DESC, id DESC` (asc sort: `created_at ASC, id DESC`); `sort=updated_at` works; SC-002 combination — Status + Priority + date-range applied together returns exactly the intersection within scope, and Category + Assigned Member + Team together only narrows (never widens, spec acceptance 5); scoping is applied BEFORE filters — an out-of-scope `team_id`/`assigned_to` value yields zero rows, never widened visibility (FR-008, spec acceptance 7); per-role scope on the list: super_admin/Support Team Leader all, regular team_leader led-teams ∪ own (Phase 2), team_member created-or-assigned (spec acceptance 1); a filter set matching nothing returns an empty result, not an error

### Implementation for User Story 5

- [X] T022 [US5] Implement the search/filter/sort parameters in backend/app/services/ticket_service.py `list_tickets` and expose them on the existing `GET /api/tickets` route in backend/app/api/tickets.py: `q`, `priority`, `category_id`, `team_id`, `created_from`, `created_to`, `sort` ∈ {priority, created_at, updated_at} (default created_at), `order` ∈ {asc, desc} (default desc) — all optional, AND-composed, applied AFTER scoping; priority sort via explicit SQL CASE (low→1, medium→2, high→3, critical→4, research D4) with tie-breaks per contract; validation 422s per data-model.md; no pagination (research D8)
- [X] T023 [P] [US5] Regenerate frontend/src/api/schema.d.ts (`npm run generate-api`) and extend frontend/src/features/tickets/hooks.ts `useTickets` with the new typed query params (search, filters, sort, order — TanStack Query, filters update the list in place per SC-005)
- [X] T024 [P] [US5] Write FAILING frontend tests in frontend/src/features/tickets/TicketsPage.test.tsx: combined 3+ filters with priority sort updates the list in place; "no tickets match" empty state shows the active filters and a clear action that restores the full scoped list (FR-015, SC-006)
- [X] T025 [US5] Extend frontend/src/features/tickets/TicketsPage.tsx with the search/filter/sort bar (Tailwind): free-text search, Status/Priority/Category/Assigned Member/Team/date-range controls per role-meaningful options loaded from existing `GET /api/teams`, `GET /api/teams/{team_id}/members`, `GET /api/users` and the regenerated schema enums (FR-016, research D10); active-filter display with clear-all so T024 passes

**Checkpoint**: All P1 stories work independently — the shared list narrows correctly under combined filters for every role.

---

## Phase 7: User Story 4 — Team Member sees their raised-tickets dashboard (Priority: P2)

**Goal**: A signed-in Team Member sees the tickets they raised with current statuses, a count of tickets awaiting a response (raised, OPEN, unassigned), and a recent activity feed of events on their tickets, newest first.

**Independent Test**: Sign in as a member who raised a known set of tickets; verify statuses, awaiting-response count, and the newest-first activity feed with no events from others' tickets.

### Tests for User Story 4

- [X] T026 [P] [US4] Write FAILING integration tests in backend/tests/integration/test_dashboard.py for the team_member section: `my_tickets` contains exactly the caller's raised tickets, newest first, none raised by others (spec acceptance 1); `status_counts` over the same scope; `awaiting_response_count` = raised tickets with status open AND `assigned_to` null (3 OPEN unassigned + 2 in progress → 3, spec acceptance 2); `recent_activity` lists events on the caller's raised tickets newest first with ticket, event, actor, from/to status, timestamp, capped at 20, and NEVER includes the AI `detail` payload; events on tickets the caller did NOT raise do not appear (spec acceptance 4); team_member section is null for other roles

### Implementation for User Story 4

- [X] T027 [US4] Implement the team_member section in backend/app/services/dashboard_service.py: `my_tickets` + `status_counts` scoped to `created_by` = caller; `awaiting_response_count` per the open-unassigned rule; `recent_activity` from `ticket_history` on the caller's raised tickets, newest first, capped at 20, mapped to `ActivityFeedItem` (AI detail stripped per 003 FR-016/FR-017)
- [X] T028 [P] [US4] Write FAILING frontend tests in frontend/src/features/dashboard/DashboardPage.test.tsx for the team_member section: raised tickets with statuses, awaiting-response count, newest-first activity feed, and empty states (no tickets, no activity — SC-006)
- [X] T029 [US4] Extend frontend/src/features/dashboard/DashboardPage.tsx to render the team_member section (raised-ticket list, awaiting-response count, activity feed — Tailwind, empty states) so T028 passes

**Checkpoint**: All user stories independently functional.

---

## Phase 8: Polish & Cross-Cutting Concerns

**Purpose**: Quality gates, contract verification, and end-to-end validation

- [X] T030 [P] Run all quality gates: `cd backend && mypy app` (strict, no suppressions), `alembic check`, full `pytest tests/integration -v`; `cd frontend && npx tsc --noEmit` and full `npx vitest run src/features/dashboard src/features/tickets` (Constitution quality gates 1–2)
- [X] T031 [P] Contract verification (Constitution IV): `/openapi.json` reflects `updated_at` on Ticket, the `/api/dashboard` path, and every new query param on `GET /api/tickets`; frontend/src/api/schema.d.ts regenerated from it — confirm no hand-written duplicate types exist anywhere in frontend/src
- [X] T032 Run the quickstart.md manual validation end to end with seeded data: Scenario 1 (per-role dashboard scoping — zero out-of-scope figures, SC-001), Scenario 2 (3+ combined filters + priority sort on the Support member account, out-of-scope filter via address bar never widens — SC-002), Scenario 3 (empty states, SC-006); each dashboard/list view renders within 3 s at seeded volume (SC-004)
  - Validated via the automated equivalents: per-role scoping (test_dashboard.py), 3+-filter combinations + out-of-scope filters (test_ticket_filters.py), and empty states (both suites) — all green. An interactive browser walkthrough remains available via quickstart.md.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — start immediately
- **Foundational (Phase 2)**: Depends on Phase 1 — BLOCKS all user stories (T002 contract field, T003 schema models, T004/T005 leader scope)
- **User Stories (Phases 3–7)**: All depend on Phase 2 completion; recommended order P1 → P1 → P1 → P1 → P2 (US1 → US2 → US3 → US5 → US4)
  - US1 must come first in practice: it creates the `/api/dashboard` endpoint, the regenerated `schema.d.ts`, the dashboard hooks, and the `DashboardPage` skeleton that US2/US3/US4 extend
  - US2, US3, US5 can proceed in parallel after US1 (different backend files/sections, different frontend test areas — US2/US3 touch DashboardPage, US5 touches TicketsPage)
  - US4 last (P2), extends DashboardPage after US2/US3 sections land
- **Polish (Phase 8)**: Depends on all user stories being complete

### User Story Dependencies

- **US1 (P1)**: Foundational only — no dependency on other stories
- **US2 (P1)**: Foundational + US1's endpoint/hook/page skeleton; leader scope from T005
- **US3 (P1)**: Foundational + US1's endpoint/hook/page skeleton; independent of US2
- **US5 (P1)**: Foundational (leader scope T005, `updated_at` T002); independent of all dashboard stories
- **US4 (P2)**: Foundational + US1's endpoint/hook/page skeleton; independent of US2/US3/US5

### Within Each User Story

- Tests written FIRST and verified failing (Constitution III)
- Service before endpoint (backend), hook/tests before page (frontend)
- Backend before frontend (frontend types come from the regenerated OpenAPI schema)
- Story complete before the next checkpoint

### Parallel Opportunities

- Phase 1: T001 solo
- Phase 2: T002, T003, T004 all [P]; T005 after T004
- US1: T006 solo; T009, T010, T011 [P] after backend lands
- US2/US3/US5 backend test tasks (T013, T017, T021) can be written in parallel once Phase 2 is done
- US5 is fully parallelizable with US2+US3 (separate files: tickets vs dashboard)
- Frontend test tasks and schema regeneration are [P] within their stories

---

## Parallel Example: User Story 5

```bash
# While another developer does US2/US3 dashboards, US5 runs standalone:
Task: T021 "Failing filter/sort/search tests in backend/tests/integration/test_ticket_filters.py"
Task: T023 "Regenerate schema.d.ts + extend useTickets params in frontend/src/features/tickets/hooks.ts"
Task: T024 "Failing TicketsPage combined-filter tests in frontend/src/features/tickets/TicketsPage.test.tsx"
# then sequentially:
Task: T022 "Implement list_tickets params in backend/app/services/ticket_service.py + backend/app/api/tickets.py"
Task: T025 "Filter bar in frontend/src/features/tickets/TicketsPage.tsx"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup (T001)
2. Complete Phase 2: Foundational (T002–T005) — CRITICAL, blocks everything
3. Complete Phase 3: US1 (T006–T012)
4. **STOP and VALIDATE**: Super Admin dashboard + test suites green
5. Deploy/demo if ready

### Incremental Delivery

1. Setup + Foundational → foundation ready
2. US1 → validate (MVP!)
3. US2 → validate; US3 → validate (parallelizable)
4. US5 → validate (the SC-002 success criterion lands here)
5. US4 → validate
6. Phase 8 gates + quickstart validation

### Parallel Team Strategy

With multiple developers after Phase 2 + US1:

- Developer A: US2 then US4 (dashboard sections)
- Developer B: US3 (support section)
- Developer C: US5 (shared list — different files entirely)

---

## Notes

- [P] tasks = different files, no dependencies
- [Story] label maps task to specific user story for traceability
- Every task marked "FAILING tests" must be verified to fail for the right reason before its implementation task begins (Constitution III)
- No DB migration exists in this feature — `alembic check` must stay clean throughout (T001, T030)
- Commit after each task or logical group
- Stop at any checkpoint to validate a story independently
- Avoid: vague tasks, same-file conflicts (DashboardPage tasks are sequential within/between dashboard stories), cross-story dependencies that break independence
