# Research: Frontend UI/UX Modernization

Feature: `006-frontend-ui-modernization` · Date: 2026-11-01

Every decision below is constrained by spec FR-034: the backend API and
OpenAPI contract are frozen. Facts verified against the codebase on
2026-11-01 are marked **[verified]**.

## Verified facts driving the decisions

- The app currently uses `useState<Tab>` in `App.tsx` for navigation; no
  router is installed. **[verified]**
- `package.json`: React 18.3, Vite 5, Tailwind 3.4, TanStack Query 5,
  Vitest 2 + Testing Library. No router, icon, chart, or toast library.
  **[verified]**
- `list_tickets` accepts filters (`status`, `q`, `priority`, `category_id`,
  `team_id`, `created_from/to`, `sort`, `order`) but **no pagination
  parameters**; every list endpoint (`/api/tickets`, `/api/teams`,
  `/api/users`, `/api/categories`) returns a full JSON array. **[verified]**
- The dashboard payload per role provides status counts, team stats,
  member workload, pending queue, decision history, activity items — no
  historical/period series. **[verified]**
- The `components/` directory is empty; no design-system primitives exist.
  **[verified]**
- Role→visible-view matrix currently hardcoded in `App.tsx` (admin:
  6 tabs; support leader: +approvals+roster; leader: +roster; member:
  +profile). **[verified]**

---

## D1 — Routing library: `react-router-dom` v7 (library mode)

**Decision**: Add `react-router-dom@7` and declare routes centrally in
`frontend/src/routes.tsx` using `createBrowserRouter`-compatible config with
`RouterProvider`. Data APIs (`loaders`) are NOT used — TanStack Query
remains the only data-fetching layer.

**Rationale**: Industry-standard, matches the constitution's mandated
"React Router" (Principle VIII), typed hooks (`useParams`,
`useSearchParams`), nested-layout `<Outlet/>` for the app shell, and
`MemoryRouter` support for jsdom tests. Library mode keeps the upgrade
path simple (no framework-mode features adopted).

**Alternatives considered**:
- *TanStack Router*: excellent typed search-param safety, but a second
  TanStack paradigm to learn for marginal gain; team/knowledge fit favors
  React Router (also constitution-named).
- *wouter*: tiny but lacks nested layouts and typed search params we want
  for URL-encoded filters.
- *Hand-rolled hash routing*: rejected — reinventing URL/history/back-
  forward correctness is exactly the class of bug this feature fixes.

## D2 — Pagination: client-side, page size 20

**Decision**: Lists fetch the full array (as the API already returns) via
TanStack Query and paginate in memory through a shared `Pagination`
component; default page size 20. Active page lives in the URL
(`?page=2`) per spec FR-006.

**Rationale**: The API contract is frozen (FR-034) and exposes no
limit/offset — server-side pagination is impossible without a backend
change, which is out of scope. Current data volumes (teams, users,
categories, tickets per org) fit comfortably in memory. Client-side
pagination also makes filter+page interplay trivial and testable.

**Alternatives considered**:
- *Backend pagination params*: rejected — violates FR-034.
- *Infinite scroll*: rejected — spec requires discrete pagination
  controls (SC-007) and deep-linkable pages.

## D3 — URL filter state: `useSearchParams` with a per-domain schema

**Decision**: Active filters and sort are mirrored into the URL query
string (`?status=open&priority=high&q=…&page=1`) via typed helpers per
feature; on mount, the list initializes from the URL, and every filter
change updates the URL (replace-navigation for typing, push for discrete
filter picks). Restoring on refresh is then free (spec FR-006).

**Rationale**: Satisfies SC-001/FR-006 and constitution Principle VIII
("view state lives in the URL"); `useSearchParams` gives typed access;
query-string filters make filtered views shareable — an explicit
constitution goal.

**Alternatives considered**:
- *Component state only*: rejected — precisely the anti-pattern the
  constitution prohibits.
- *Global store for filters*: rejected — duplicated state; URL is the
  source of truth.

## D4 — Icons: `lucide-react`

**Decision**: Add `lucide-react` as the single icon source for badges,
KPI tiles, empty states, and icon-only buttons.

**Rationale**: Tree-shaken per-icon imports (bundle cost only for used
icons), consistent 24px stroke style matching a modern design system,
first-class React 18 support, permissive license. Directly serves
FR-015/FR-022/FR-033.

**Alternatives considered**:
- *heroicons / react-icons*: comparable; lucide has the broadest coherent
  set and simplest import model. Either would pass; lucide chosen.
- *Inline hand-drawn SVGs*: rejected — inconsistent style, slow to
  produce, hard to keep uniform across ~30 icons.

## D5 — Charts: hand-rolled SVG components (no chart library)

**Decision**: Implement two small accessible SVG chart components in
`components/ui/charts/`: `DonutChart` (status breakdown) and
`BarChart` (team-wise distribution). Values render only from existing
dashboard payload fields; each chart keeps its adjacent data table as the
accessible, always-present fallback (the dashboard already renders those
tables today).

**Rationale**: Only two chart forms are required (FR-016); both are
straightforward in SVG (donut via stroke-dasharray arcs, bars via
rect + labels). Constitution Principle I (Simplicity First) requires
justifying every dependency — a full chart library cannot be justified
for two static chart types, and hand-rolled components are fully
unit-testable with Vitest/jsdom. No tooltip/zoom/animation requirements
exist in the spec.

**Alternatives considered**:
- *Recharts (~100 kB+)*: the standard choice for rich charts, but
  overkill here; rejected on Principle I grounds (documented, not hidden).
- *Chart.js*: canvas-based — inaccessible DOM output and heavier still.
- *CSS-only bars + no donut*: insufficient — spec names bar/pie/donut
  forms.

## D6 — Toasts: custom context provider + `aria-live` viewport

**Decision**: A `ToastProvider` + `useToast()` hook in
`components/ui/Toast.tsx`: success/error variants, auto-dismiss after
5 s, stacked viewport bottom-right, `role="status"`/`aria-live="polite"`
for success and `role="alert"` for errors, non-blocking (FR-029/FR-030).
Mutations across features call `useToast()` in their `onSuccess`/
`onError` handlers alongside TanStack invalidation.

**Rationale**: The requirement is notifications for ~13 named actions —
a provider is ~120 lines, fully testable in jsdom, and consistent with
the hand-rolled modal choice; it avoids a dependency for a component
with no exotic needs.

**Alternatives considered**:
- *sonner / notistack*: richer animation/pause-on-hover; rejected —
  spec needs visible confirmation + auto-dismiss only (Principle I).

## D7 — Modal: custom accessible dialog with hand-written focus trap

**Decision**: One shared `Modal` component in `components/ui/Modal.tsx`
used by every entity's create/edit flow: portal to `document.body`,
`role="dialog"` + `aria-modal` + `aria-labelledby`, Escape-to-close,
Tab/Shift+Tab cycling across focusable descendants, focus moved to the
dialog on open and restored to the triggering element on close,
scroll-lock while open, backdrop click closes (form-dirty confirm
deferred — see Assumptions in spec).

**Rationale**: Native `<dialog>.showModal()` would provide most of this
for free, but jsdom does not implement it, making TDD of the behavior
impossible without polyfills (Principle III burden). Hand-rolled gives
~150 lines of test-first code covering exactly FR-031/FR-033, and one
implementation is shared by all entities.

**Alternatives considered**:
- *@headlessui/react Dialog*: battle-tested trap, but a new dependency
  for a single component; rejected on Principle I (documented).
- *Native `<dialog>`*: rejected due to jsdom/testability (above).
- *Radix UI primitives*: larger adoption surface than needed.

## D8 — Design tokens: Tailwind theme extension + semantic status colors

**Decision**: Extend `tailwind.config.js` (or CSS variables in
`index.css`) with a spacing/typography scale already implicit in
Tailwind defaults plus semantic status/priority color tokens:
`status-open` (blue), `status-in_progress` (indigo), `status-on_hold`
(amber), `status-pending_approval` (violet), `status-done` (green),
`status-rejected` (red); `priority-critical/high/medium/low` scale.
`Badge.tsx` maps `TicketStatus`/`TicketPriority` (typed from
`schema.d.ts`) to tokens + lucide icons in one place, so the mapping is
single-sourced (Principle VI spirit).

**Rationale**: Single mapping point guarantees FR-022's "identical
everywhere"; Tailwind tokens keep strict-typing discipline by keying the
map on the generated union types, so an API enum change is a compile
error, not a silent style gap.

**Alternatives considered**:
- *Per-page ad-hoc class strings*: rejected — that is the current
  inconsistency being fixed.
- *CSS-in-JS*: rejected — adds runtime/deps against the existing
  Tailwind stack.

## D9 — Route table and role guards: one enforcement point

**Decision**: `routes.tsx` declares every route with its access
requirement; a `<RequireRole roles={...}>` wrapper (reading the existing
`AuthContext`) renders an access-denied view or redirects to
`/dashboard` when the role lacks access — never rendering the forbidden
page (spec FR-004, constitution Principle VIII). The role→view matrix
moves verbatim from `App.tsx` (admin 6 views; support-leader
+approvals+roster; leader +roster; member +profile), keeping the
documented rule that the server enforces all permissions and the client
guard is UX only. Entity 404s (FR-005) render a shared `NotFoundState`
when the detail query returns 404.

**Route/access matrix** (from verified `App.tsx` + spec):

| Route | super_admin | support leader | other leader | member |
|---|---|---|---|---|
| `/dashboard` | ✓ | ✓ | ✓ | ✓ |
| `/tickets`, `/tickets/:id`, `/tickets/new` | ✓ | ✓ | ✓ | ✓ |
| `/approvals` | ✓ | ✓ | ✗ | ✗ |
| `/teams`, `/teams/:id`, `/teams/new` | ✓ | ✗ | ✗ | ✗ |
| `/users`, `/users/:id` | ✓ | ✗ | ✗ | ✗ |
| `/categories`, `/categories/:id` | ✓ | ✓ | ✓ | ✓ |
| `/roster` | ✓* | ✓ | ✓ | ✗ |
| `/profile` | ✗ | ✗ | ✗ | ✓ |

\* admin gets roster via users/teams views; matching current behavior
(only reachable for leaders today) — final availability confirmed in
tasks against spec FR-001's "every primary view" rule.

**Rationale**: Mirrors the backend's single-enforcement-point pattern
(`core/dependencies.py`) on the client; one table = one place to audit.

**Alternatives considered**:
- *Guard scattered per-page*: rejected — drift risk, contradicts the
  project's layering philosophy.
- *Route-level data fetching with loaders doing auth*: rejected — keeps
  TanStack Query as sole data layer (D1).

## D10 — Number formatting: one `lib/format.ts` module

**Decision**: All displayed numerics render through `lib/format.ts`:
`formatHours(value)` → rounds to ≤2 decimals and returns `"—"` for
null/undefined; `formatNumber`, `formatPercent` follow the same
contract. The module is pure and exhaustively unit-tested; pages are
forbidden from rendering raw metric values (checked in review + tests).

**Rationale**: One pure module satisfies FR-012/FR-013 everywhere at
once and is trivially testable — the exact "simple, transparent" unit
the constitution favors (Principle VI).

**Alternatives considered**:
- *Intl.NumberFormat inline per page*: rejected — drifts, duplicates
  logic (Principle IV's no-duplicate-contract spirit applied to UI
  conventions).
- *Third-party formatting lib*: unjustifiable for rounding + a
  placeholder (Principle I).

---

## Resolved unknowns

All Technical Context fields were resolvable from the codebase; none
remain NEEDS CLARIFICATION. Open items deliberately deferred to
`/speckit-tasks` granularity: exact skeleton shapes per page and chart
axis/legend styling (both cosmetic, testable via presence/class
contracts rather than pixel specs).
