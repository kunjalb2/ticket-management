---
description: "Task list for feature 006-frontend-ui-modernization"
---

# Tasks: Frontend UI/UX Modernization

**Input**: Design documents from `/specs/006-frontend-ui-modernization/`

**Prerequisites**: plan.md (required), spec.md (required), research.md (decisions D1–D10), data-model.md, contracts/routes.md, contracts/ui-components.md, quickstart.md

**Tests**: Test-First Development is NON-NEGOTIABLE per `.specify/memory/constitution.md` (Principle III). Every story phase begins with failing-test tasks; implementation tasks follow only after tests fail for the right reason. Backend untouched throughout — no Alembic, no `npm run generate-api` (FR-034).

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: Which user story this task belongs to (US1–US8 per spec.md)
- Exact file paths included in every description

## Path Conventions

Web app: all work under `frontend/` (backend frozen). Shared primitives in `frontend/src/components/ui/`, pure helpers in `frontend/src/lib/`, route table in `frontend/src/routes.tsx`.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Dependencies and test harness needed by every story.

- [X] T001 Install `react-router-dom@^7` and `lucide-react` as dependencies in `frontend/package.json` (research D1, D4); run `npm install` and verify `npm run dev` still boots
- [X] T002 [P] Add semantic status/priority color tokens to `frontend/tailwind.config.js` per research D8: `status-open` (blue), `status-in_progress` (indigo), `status-on_hold` (amber), `status-pending_approval` (violet), `status-done` (green), `status-rejected` (red), and `priority-critical/high/medium/low` scale
- [X] T003 [P] Add a `renderWithRouter()` helper (wraps Testing Library render in `MemoryRouter` + `Routes`) to `frontend/src/test-utils.tsx` so all page tests can exercise URL-driven rendering in jsdom

**Checkpoint**: Deps installed, tokens available, router test harness ready.

---

## Phase 2: Foundational (Blocking Prerequisites)

None. US1 establishes the routed shell that every later story edits pages
within; its completion is the only cross-story prerequisite (recorded in
Dependencies below). No other infrastructure blocks story work.

---

## Phase 3: User Story 1 — Bookmarkable, Refresh-Safe Views (Priority: P1) 🎯 MVP

**Goal**: Replace `useState<Tab>` navigation with real URL routing; every primary view and entity detail view loads directly, refresh-safe, role-garded.

**Independent Test**: Render each route in `MemoryRouter` at its URL and assert the right page mounts; navigate a guarded URL as a forbidden role and assert access-denied; manually refresh on `/tickets/42` per quickstart Scenario A.

### Tests for User Story 1 (write FIRST, verify they FAIL)

- [X] T004 [P] [US1] Write failing routing tests in `frontend/src/routes.test.tsx`: each contract route (contracts/routes.md rows 1–17) renders its view at its URL; `/` redirects to `/dashboard`; unknown URL renders app not-found; `/tickets/99999` renders entity not-found state; member role at `/users` and `/approvals` gets access-denied without admin content; Support team leader can access `/approvals` and `/roster`; nested URL `/tickets/42` highlights the Tickets nav item
- [X] T005 [P] [US1] Write failing shell tests in `frontend/src/App.test.tsx`: header + primary nav render from route context (not tab state); nav uses `NavLink` active styling; sign-out still works

### Implementation for User Story 1

- [X] T006 [US1] Create the route table in `frontend/src/routes.tsx` implementing every row of `specs/006-frontend-ui-modernization/contracts/routes.md` (paths, access roles, redirect `/` → `/dashboard`, catch-all), using react-router v7 library mode with `RouterProvider` (research D1, D9)
- [X] T007 [US1] Implement `RequireRole` guard in `frontend/src/components/RequireRole.tsx`: reads `AuthContext`, renders access-denied view (or redirect to `/dashboard`) when role not in `roles`, never mounting the forbidden page; server remains the authority (comment documents FR-004)
- [X] T008 [P] [US1] Implement shared `NotFoundState` in `frontend/src/components/NotFoundState.tsx` (icon, message, link back to section list) and a tiny `useEntityQuery` wrapper pattern note in `frontend/src/features/` pages for mapping 404 query errors to it (FR-005)
- [X] T009 [US1] Convert `frontend/src/App.tsx` into the routed shell: keep header/user info/logout, replace tab buttons with `NavLink` primary nav driven by the role matrix from the current `tabs` logic, render `<Outlet/>`; remove `type Tab` and `useState<Tab>` entirely; mount `RouterProvider` with `routes.tsx` in `frontend/src/main.tsx`
- [X] T010 [US1] Update all existing page tests (`frontend/src/features/**/*.test.tsx`) to render through `renderWithRouter`; pages receiving `user`/`isAdmin` props now read from `AuthContext` inside the router tree
- [X] T011 [US1] Verify: `npm run test` and `npx tsc --noEmit` pass; manual check of quickstart Scenarios A (refresh/deep link) and B (role guards) with the dev servers running

**Checkpoint**: MVP — app is fully navigable by URL; refresh-safe; tab logic gone.

---

## Phase 4: User Story 2 — Dedicated Create/Edit Flows for Every Entity (Priority: P1)

**Goal**: No list view permanently renders a create/edit form; all entity create/edit happens in modals or dedicated routes (constitution IX).

**Independent Test**: Load each list page and assert no form is present; click each "New …" action and assert modal/dedicated route opens; submit and assert list updates without full reload (quickstart Scenario C).

### Tests for User Story 2 (write FIRST, verify they FAIL)

- [X] T012 [P] [US2] Write failing Modal tests in `frontend/src/components/ui/Modal.test.tsx` per `contracts/ui-components.md`: portal render, `role="dialog"` + `aria-modal` + `aria-labelledby`, focus enters on open, Tab/Shift+Tab cycle within, Escape closes, focus returns to trigger, backdrop click closes, background scroll locked
- [X] T013 [P] [US2] Write failing tests in `frontend/src/features/teams/TeamsPage.test.tsx`: no inline form on load; "New Team" opens modal; create submits → modal closes, list contains new team (query invalidated); edit action opens modal pre-filled; save updates list
- [X] T014 [P] [US2] Write failing tests in `frontend/src/features/users/UsersPage.test.tsx`: no inline form; "New User" modal create; edit modal; role change flows through modal; list updates after each
- [X] T015 [P] [US2] Write failing tests in `frontend/src/features/categories/CategoriesPage.test.tsx`: no inline form; "New Category" modal; edit modal; approval-flag change via modal; read-only roles see no create/edit actions
- [X] T016 [P] [US2] Write failing tests in `frontend/src/features/tickets/NewTicketPage.test.tsx`: `/tickets/new` renders the create form at its own URL; cancel returns to `/tickets`; successful submit navigates to `/tickets/:id` of the created ticket
- [X] T017 [P] [US2] Write failing tests in `frontend/src/features/tickets/ApprovalsQueue.test.tsx`: approve/reject open confirmation modal dialogs (comment input preserved on failed submit); no forms are stacked on the queue page; decision updates the queue

### Implementation for User Story 2

- [X] T018 [US2] Implement `Modal` in `frontend/src/components/ui/Modal.tsx` per contract (research D7): hand-written focus trap, Escape, focus restore, scroll lock — make T012 green
- [X] T019 [US2] Rework `frontend/src/features/teams/TeamsPage.tsx`: delete stacked inline form; add primary "New Team" `Button` opening `TeamFormModal` (new `frontend/src/features/teams/TeamFormModal.tsx` hosting the existing form fields); row/detail edit opens the same modal — make T013 green
- [X] T020 [US2] Rework `frontend/src/features/users/UsersPage.tsx` with `UserFormModal` in `frontend/src/features/users/UserFormModal.tsx` (create/edit/role-change) — make T014 green
- [X] T021 [US2] Rework `frontend/src/features/categories/CategoriesPage.tsx` with `CategoryFormModal` in `frontend/src/features/categories/CategoryFormModal.tsx` (create/edit/approval-flag) — make T015 green
- [X] T022 [US2] Create `frontend/src/features/tickets/NewTicketPage.tsx` at route `/tickets/new` (reusing existing ticket create fields/hooks); remove the inline ticket form from `frontend/src/features/tickets/TicketsPage.tsx`; "New Ticket" button navigates to `/tickets/new` — make T016 green
- [X] T023 [US2] Rework `frontend/src/features/tickets/ApprovalsQueue.tsx`: approve/reject open small `Modal` confirm dialogs with comment input — make T017 green; also convert any inline status/assign forms on `frontend/src/features/tickets/TicketDetail.tsx` to modal-based actions
- [X] T024 [US2] Verify: `npm run test` + `npx tsc --noEmit`; manual quickstart Scenario C walkthrough across all four entities

**Checkpoint**: Constitution Principle IX satisfied on every entity; both P1 stories delivered.

---

## Phase 5: User Story 3 — Trustworthy Number Formatting Everywhere (Priority: P2)

**Goal**: One pure formatting module; no raw floats, `NaN`, `undefined`, or `null` ever rendered; empty metrics show "—".

**Independent Test**: Render the support workload table with fractional/undefined averages and assert rounded/placeholder output (quickstart Scenario E).

### Tests for User Story 3 (write FIRST, verify they FAIL)

- [X] T025 [P] [US3] Write failing unit tests in `frontend/src/lib/format.test.ts` for `formatHours` (0.00148148… → "0"; 1.567 → "1.57"; null/undefined/NaN → "—"; < 0.005 → "0"), `formatCount`, `formatPercent` (0.254 → "25.4%"), `formatDate` — cases verbatim from `specs/006-frontend-ui-modernization/data-model.md` §5
- [X] T026 [P] [US3] Write failing render tests in `frontend/src/features/dashboard/DashboardPage.test.tsx`: workload rows with fractional `avg_completion_hours` display ≤2 decimals; undefined shows "—"; no raw float strings appear anywhere in the rendered dashboard

### Implementation for User Story 3

- [X] T027 [US3] Implement `frontend/src/lib/format.ts` with `formatHours`/`formatCount`/`formatPercent`/`formatDate` exactly per data-model §5 (research D10) — make T025 green
- [X] T028 [US3] Route every numeric render in `frontend/src/features/dashboard/DashboardPage.tsx` (and the existing `formatHours` call) through `lib/format.ts`; grep-sweep `frontend/src/features/**/*.tsx` for other raw metric renders and convert them — make T026 green
- [X] T029 [US3] Verify quickstart Scenario E manually (all pages, all roles); confirm zero raw floats/NaN/undefined in DOM

---

## Phase 6: User Story 4 — Role-Aware Dashboard Landing Experience (Priority: P2)

**Goal**: Purpose-built dashboard per role: color-coded iconed KPI tiles, SVG charts, role-specific "Needs Attention" at top, tile↔table consistency, responsive reflow. Depends on US1 (routed) and US3 (formatting).

**Independent Test**: Render dashboard for each role fixture and assert tiles/charts/Needs Attention per spec FR-014…FR-020; assert mobile-width reflow classes (quickstart Scenario D).

### Tests for User Story 4 (write FIRST, verify they FAIL)

- [X] T030 [P] [US4] Write failing tests in `frontend/src/components/ui/Badge.test.tsx`: each `TicketStatus`/`TicketPriority` maps to its token color + icon + human label (map in research D8); unknown value renders neutral badge without crashing; label text present (color never sole signal)
- [X] T031 [P] [US4] Write failing tests in `frontend/src/components/ui/charts/DonutChart.test.tsx` and `BarChart.test.tsx`: correct number of segments/bars for data, `role="img"` + `aria-label` summarizing values, zero-data renders empty-state message not empty axes (FR-016)
- [X] T032 [US4] Write failing tests in `frontend/src/features/dashboard/DashboardPage.test.tsx` (extend): per-role sections (Super Admin org tiles + approvals "Needs Attention"; Team Leader team queue + pending approvals; Support status/priority workload + critical open; Member own tickets + recent activity); KPI tile number equals matching table cell (FR-019); tiles color-coded with icons and large numerals (FR-015); responsive single-column classes at `md`/`sm` breakpoints (FR-020)

### Implementation for User Story 4

- [X] T033 [US4] Implement `frontend/src/components/ui/Badge.tsx` (single typed status/priority map, research D8) — make T030 green; delete `frontend/src/features/tickets/StatusBadge.tsx` once callers move over (US5 finishes sweep)
- [X] T034 [P] [US4] Implement `frontend/src/components/ui/Card.tsx` (elevation `flat`/`raised`, title/actions header) and SVG `DonutChart.tsx`/`BarChart.tsx` in `frontend/src/components/ui/charts/` (research D5: donut via stroke-dasharray, bars via rect; tables stay as accessible fallback) — make T031 green
- [X] T035 [US4] Rebuild `frontend/src/features/dashboard/DashboardPage.tsx`: role-aware sections from existing `hooks.ts` payloads verbatim (no recomputed aggregates — data-model §4), KPI tiles as `Card` + `Badge` colors + lucide icons, `NeedsAttention` section component in `frontend/src/features/dashboard/NeedsAttention.tsx` pinned at top per role, charts beside their data tables, responsive grid classes — make T032 green
- [X] T036 [US4] Verify: `npm run test` + `npx tsc --noEmit`; manual quickstart Scenario D for all four roles incl. tablet/mobile widths and zero-data empty states

---

## Phase 7: User Story 5 — Consistent Modern Design System (Priority: P3)

**Goal**: Every page uses shared primitives: buttons, empty states, skeletons, badges, elevation; no plain-bordered-box remnants. Depends on US4 (Badge/Card exist).

**Independent Test**: Render each list/detail page with a pending query (skeleton visible) and empty data (EmptyState visible); compare button variants across pages (quickstart Scenario pair checks).

### Tests for User Story 5 (write FIRST, verify they FAIL)

- [X] T037 [P] [US5] Write failing tests in `frontend/src/components/ui/Button.test.tsx`: `primary`/`secondary`/`destructive` variant classes, `loading` disables + shows spinner, visible focus ring class, size variants
- [X] T038 [P] [US5] Write failing tests in `frontend/src/components/ui/EmptyState.test.tsx` and `Skeleton.test.tsx`: icon+title+action render; `SkeletonTable`/`SkeletonCards` composites render expected shapes; no content bleed-through

### Implementation for User Story 5

- [X] T039 [P] [US5] Implement `frontend/src/components/ui/Button.tsx` and `frontend/src/components/ui/EmptyState.tsx` + `Skeleton.tsx` per `contracts/ui-components.md` — make T037/T038 green
- [X] T040 [US5] Apply the primitives across `frontend/src/features/teams/`, `users/`, `categories/` lists and detail pages: `Button` for all actions, `Badge` for statuses, `EmptyState` on empty queries, `Skeleton` on pending queries, `Card` shells
- [X] T041 [US5] Apply the primitives across `frontend/src/features/tickets/` (list, detail, approvals — replacing the last `StatusBadge` usages) and `frontend/src/features/roster/` + `skill-profile/` pages; consistent spacing/typography classes per the token scale
- [X] T042 [US5] Verify: visual walkthrough of all pages for uniformity; `npm run test` + `npx tsc --noEmit` green; no `StatusBadge.tsx` remnants

---

## Phase 8: User Story 6 — List View Ergonomics (Priority: P3)

**Goal**: Client-side pagination (page in URL), sticky headers, responsive collapse, grouped collapsible filter bar preserving every existing ticket filter/sort. Depends on US1 (URL state) and US5 (primitives).

**Independent Test**: Render tickets list with >20 rows: pager present, `?page=2` switches rows, filters survive page change, header sticky class present, mobile-width card rows render (quickstart Scenario F).

### Tests for User Story 6 (write FIRST, verify they FAIL)

- [X] T043 [P] [US6] Write failing tests in `frontend/src/components/ui/Pagination.test.tsx`: range display, prev/next callbacks, hidden when `total ≤ pageSize`, out-of-range page clamps to last valid page (spec edge case)
- [X] T044 [P] [US6] Write failing tests in `frontend/src/components/ui/DataTable.test.tsx`: sticky header classes, responsive card-row rendering below `md` with column labels, `emptyState` slot, `rowAction` renders links (never inline edit controls)
- [X] T045 [P] [US6] Write failing tests in `frontend/src/components/ui/FilterBar.test.tsx`: collapsible panel with active-count badge, grouped labeled controls, "Clear all" resets, stateless/controlled behavior
- [X] T046 [P] [US6] Write failing tests in `frontend/src/features/tickets/queryState.test.ts`: parse/serialize every `TicketListQuery` param from `specs/006-frontend-ui-modernization/data-model.md` §2 (q, status, priority, category, assignee, team, from, to, sort, order, page); invalid values fall back to defaults; page clamps ≥ 1

### Implementation for User Story 6

- [X] T047 [P] [US6] Implement `frontend/src/components/ui/Pagination.tsx` — make T043 green
- [X] T048 [P] [US6] Implement `frontend/src/components/ui/DataTable.tsx` — make T044 green
- [X] T049 [US6] Implement `frontend/src/features/tickets/queryState.ts` (typed parse/serialize via `useSearchParams`, replace-on-typing / push-on-select per research D3) — make T046 green
- [X] T050 [US6] Implement `frontend/src/components/ui/FilterBar.tsx` — make T045 green
- [X] T051 [US6] Rework `frontend/src/features/tickets/TicketsPage.tsx`: `FilterBar` groups holding ALL existing filters (search, status, priority, category, assignee, team, date range) + sort options (FR-027 — none dropped); client-side `Pagination` over filtered/sorted rows (page size 20, research D2); `DataTable` shell; URL-synced state via `queryState.ts`
- [X] T052 [US6] Apply `Pagination` + `DataTable` + simple `FilterBar` (q / active toggle) to `frontend/src/features/teams/TeamsPage.tsx`, `users/UsersPage.tsx`, `categories/CategoriesPage.tsx`; same for `ApprovalsQueue.tsx` (pending-approval subset)
- [X] T053 [US6] Verify quickstart Scenario F manually (pagination + filters + refresh restore + mobile collapse); `npm run test` + `npx tsc --noEmit` green

---

## Phase 9: User Story 7 — Visible Feedback for Every Action (Priority: P3)

**Goal**: Toast on success/failure for all named actions across all entities (FR-029). Depends on US2 (modal flows own the mutation callbacks).

**Independent Test**: Fire a success and a failed mutation in tests; assert toast appears with correct role/variant, auto-dismisses, does not block (quickstart Scenario G).

### Tests for User Story 7 (write FIRST, verify they FAIL)

- [X] T054 [P] [US7] Write failing tests in `frontend/src/components/ui/Toast.test.tsx`: `show()` renders message in viewport, success uses `aria-live="polite"`/`role="status"`, error uses `role="alert"`, auto-dismiss after 5 s (fake timers), stacking, pointer-events pass through viewport container

### Implementation for User Story 7

- [X] T055 [US7] Implement `frontend/src/components/ui/Toast.tsx` (`ToastProvider` + `useToast` + viewport, research D6); mount provider in the shell (`frontend/src/routes.tsx`/`App.tsx` tree) — make T054 green
- [X] T056 [P] [US7] Wire toasts into ticket mutations (created, approved, rejected, assigned, commented, status-changed) in `frontend/src/features/tickets/` mutation `onSuccess`/`onError` handlers (pages: TicketsPage, NewTicketPage, TicketDetail, ApprovalsQueue)
- [X] T057 [P] [US7] Wire toasts into teams (created/edited), users (created/edited/role-changed), categories (created/edited/approval-flag-changed) in the respective `*FormModal` handlers
- [X] T058 [US7] Verify quickstart Scenario G manually across all 13 named actions incl. one forced failure; `npm run test` green

---

## Phase 10: User Story 8 — Accessibility Hardening (Priority: P3)

**Goal**: Visible focus everywhere, aria-labels on every icon-only control, keyboard-complete modals on every entity form (FR-031…FR-033). Modal mechanics already TDD'd in US2; this story audits and completes coverage.

**Independent Test**: Keyboard-only walkthrough of every modal form; aria-label assertions on icon-only buttons and badges (quickstart Scenario H).

### Tests for User Story 8 (write FIRST, verify they FAIL)

- [X] T059 [P] [US8] Write failing keyboard/a11y tests for the entity modals in `frontend/src/features/teams/TeamFormModal.test.tsx`, `users/UserFormModal.test.tsx`, `categories/CategoryFormModal.test.tsx`, `tickets/NewTicketPage.test.tsx`: full Tab cycle lands on every control, submit works keyboard-only, Escape cancels without submitting, focus returns to trigger
- [X] T060 [P] [US8] Write failing aria-label tests across row-action/icon-only buttons in list pages (`TeamsPage.test.tsx`, `UsersPage.test.tsx`, `CategoriesPage.test.tsx`, tickets rows): each icon-only button has accessible name; `Badge` announces status text (already icon+text — assert)

### Implementation for User Story 8

- [X] T061 [US8] Add global visible-focus styles (`:focus-visible` ring utility) in `frontend/src/index.css` and audit/fix every interactive control for keyboard visibility (FR-032)
- [X] T062 [US8] Add `aria-label`s to all icon-only row/detail actions and confirm `Badge`/`Modal` labels satisfy FR-033 — make T059/T060 green
- [X] T063 [US8] Verify quickstart Scenario H: keyboard-only walkthrough of every modal and screen-reader/DOM check of icon buttons and badges

---

## Phase 11: Polish & Cross-Cutting Concerns

- [X] T064 Remove dead code: any leftover tab-state logic, unused inline-form components/CSS, `frontend/src/features/tickets/StatusBadge.tsx` remnants; grep for `useState<Tab>` and old form containers
- [X] T065 [P] Update `CLAUDE.md` Frontend architecture section: routed shell (`routes.tsx` + `RequireRole`), `components/ui/` primitives, `lib/format.ts`, URL-encoded filter state
- [X] T066 Run the full gate suite end-to-end: `npm run test`, `npx tsc --noEmit`, `npm run build`; then the complete manual `specs/006-frontend-ui-modernization/quickstart.md` pass (Scenarios A–H)

---

## Dependencies & Completion Order

```text
Phase 1 (Setup) ──► US1 (routed shell) ──► US2 (forms in modals/routes)
                                        ├─► US3 (formatting) ──► US4 (dashboard: needs US1 routes + US3 format)
                                        ├─► US5 (design system: needs US4's Badge/Card)
                                        │        └─► US6 (lists: needs US1 URL state + US5 primitives)
                                        ├─► US7 (toasts: needs US2 mutation flows)
                                        └─► US8 (a11y: needs US2 modals + US5 buttons)
Phase 11 (Polish) after all stories
```

- **US1 → US2**: strict (all pages must live in the router before form rework).
- **US3 → US4**: strict (dashboard renders numbers).
- **US4 → US5**: soft (Badge/Card land in US4; US5 sweeps remaining pages).
- **US5 → US6**: soft (FilterBar/DataTable style consistently once primitives exist).
- **US2 → US7, US2 → US8, US5 → US8**: soft dependencies.
- **US3, US5(+US4), US6, US7, US8** are otherwise independent of each other.

### Parallel opportunities

- Within Setup: T002/T003 run alongside T001's install.
- Within stories: all failing-test tasks (T012–T017, T025/T026, T030/T031, T037/T038, T043–T046, T054, T059/T060) are `[P]` — different files.
- Across stories (after their deps): US3 ∥ US5 ∥ US7 can proceed once US2 lands; US6 trails US5; US8 last.
- Test-writer and implementer for *different* stories can run concurrently once the test files don't overlap.

## Implementation Strategy

1. **MVP first**: Phases 1–4 (Setup + US1 + US2) deliver the two P1 stories — a routed, refresh-safe app with no inline forms anywhere. This alone satisfies constitution Principles VIII and IX and spec SC-001/SC-002.
2. **Correctness next**: US3 + US4 (Phases 5–6) fix the numbers and elevate the dashboard (SC-003/SC-004).
3. **Experience last**: US5 → US6 → US7 → US8 (Phases 7–10) layer the design system, list ergonomics, feedback, and accessibility (SC-005…SC-007).
4. Each story phase ends with its own verification task (tests + `tsc`) — never batch verification past a story boundary.
5. Constitution reminders in-scope for every task: tests written before implementation; no `any`; types only from `src/api/client.ts`; no endpoint or `schema.d.ts` changes.
