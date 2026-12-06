# Quickstart: Validating Frontend UI/UX Modernization

Feature: `006-frontend-ui-modernization` · Date: 2026-11-01

End-to-end validation scenarios proving the spec's success criteria.
Automated checks first (CI-shaped), then manual browser walkthroughs.
Backend setup is the standard project rig — **no backend changes are
involved and `/openapi.json` is not regenerated.**

## Prerequisites

```bash
# Backend on :8000 (MySQL 8 on localhost:3306, root / no password)
cd backend
.venv/Scripts/alembic upgrade head
.venv/Scripts/python -m uvicorn app.main:app --reload --port 8000

# Bootstrapped users for each role (create once via the admin UI or scripts):
#   super_admin, team_leader (Support team), team_leader (other team),
#   support member, regular member
```

```bash
# Frontend on :5173 (proxies /api to :8000)
cd frontend
npm install        # brings in the two new deps: react-router-dom, lucide-react
npm run dev
```

## Automated gates (must all pass)

```bash
cd frontend
npm run test          # vitest — includes new routing/guard/modal/format/dashboard/a11y tests
npx tsc --noEmit      # strict type gate
npm run build         # tsc + vite production build
```

Expected: all green. No `npm run generate-api` — `src/api/schema.d.ts` is
unchanged by this feature (spec FR-034).

## Scenario A — Refresh-safe deep links (SC-001, US1)

1. Sign in as Super Admin → land on `/dashboard`.
2. Navigate Tickets → open ticket 42 → URL is `/tickets/42`.
3. Press **F5** → ticket 42 detail page re-renders (not dashboard).
4. Open `/teams/5` and `/users/12` in new tabs → each loads its detail page.
5. Browser **Back** from `/tickets/42` → returns to `/tickets` with prior
   filters/page intact.
6. Paste a nonsense URL (`/tickets/99999`) → not-found state with a link
   back to the list.

## Scenario B — Role guards (FR-004)

1. Sign in as a regular Member; paste `/users` and `/approvals` →
   access-denied view or redirect; no admin content renders.
2. Sign in as Team Leader (non-Support); paste `/approvals` → denied.
3. Sign in as Support Team Leader → `/approvals` loads the queue.

## Scenario C — No inline forms anywhere (SC-002, US2)

1. Visit `/tickets`, `/teams`, `/users`, `/categories`, `/approvals`:
   **no create/edit form is permanently visible** on any of them.
2. Click "New Team" → modal opens; create → modal closes, toast appears,
   list shows the new team without a manual reload.
3. Edit a category from its row/detail → modal (or dedicated route) opens;
   submit → toast; cancel/Escape → list untouched.
4. Create a ticket via `/tickets/new` → dedicated route form; submit →
   navigates to the new ticket's detail page; toast shown.

## Scenario D — Dashboard per role (SC-004, US4)

1. Super Admin: color-coded iconed KPI tiles (open=blue, on-hold=amber,
   done=green, rejected=red), team-distribution bar chart, status donut,
   "Needs Attention" with pending approvals at top; tile numbers equal the
   table numbers beneath.
2. Team Leader: team queue tiles + approvals-awaiting-decision section.
3. Support member: workload by status + priority; critical open surfaced.
4. Member: own tickets, status counts, recent activity.
5. Narrow viewport to tablet (~768px) and mobile (~375px): cards reflow to
   a single column; no horizontal scrolling or clipped charts.
6. On a fresh deployment with zero tickets: charts degrade to empty-state
   messages (FR-016).

## Scenario E — Formatting (SC-003, US3)

1. Support-member workload table (Super Admin dashboard): "Avg completion
   (hours)" shows ≤2 decimals; a member with no completions shows "—".
2. Spot-check every page: no raw floats, `NaN`, `undefined`, or `null`
   rendered anywhere.

## Scenario F — List ergonomics (SC-007, US6)

1. `/tickets` with >20 rows: pagination controls; page via `?page=2`;
   filters survive page changes; refresh with filters set restores them.
2. Scroll a long list → header stays visible.
3. Open the "Filters" panel → search, status, priority, category,
   assignee, team, date range, and sort all present and working.
4. At ~375px width, tables render as stacked card rows — no horizontal
   scrolling.

## Scenario G — Toasts (SC-005, US7)

Perform each: ticket create/approve/reject/assign/comment/status change;
team create/edit; user create/edit/role change; category create/edit/
approval-flag change. Expect a success toast within ~1 s of each. Force a
failure (e.g. invalid form input) → error toast, no silent state change.

## Scenario H — Accessibility (SC-006, US8)

1. Keyboard only: open any modal → focus enters it; Tab cycles only within
   it; focus indicator visible; Escape closes; focus returns to the
   trigger.
2. Icon-only buttons and status badges: screen reader (or DOM inspection)
   announces purpose/status; color is never the only signal.
