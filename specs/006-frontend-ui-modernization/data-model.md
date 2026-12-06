# Data Model: Frontend UI/UX Modernization

Feature: `006-frontend-ui-modernization` · Date: 2026-11-01

**This feature adds no persistent entities and no backend fields.** It
introduces three presentation-layer models — the route table, URL state
schemas, and in-memory UI state — all typed against the existing generated
contract (`frontend/src/api/schema.d.ts`), which remains the single source
of truth for domain types (constitution Principle II / IV).

## 1. Route table (conceptual entity: `RouteDefinition`)

Declared once in `frontend/src/routes.tsx` (research D9). Full contract in
[contracts/routes.md](./contracts/routes.md).

| Field | Type | Notes |
|---|---|---|
| `path` | string | e.g. `/tickets/:id`; static segments, no optional params |
| `element` | component | page component rendered in the app shell `<Outlet/>` |
| `access` | `UserRole[]` or `"any"` | roles allowed; enforced by `<RequireRole>` |
| `breadcrumb` | label | shown in shell for detail routes |

Navigation state transitions: none (URL is the state). Refresh/back-forward
re-resolve the URL through the guards.

## 2. URL state schemas (per list view)

Active filters/page/sort are encoded as query parameters. Owned by one typed
helper per feature (research D3); unknown or invalid values fall back to
defaults silently on parse (never crash on a malformed link).

### `TicketListQuery` (`/tickets`)

| Param | Type | Values | Default |
|---|---|---|---|
| `q` | string | free text | — |
| `status` | `TicketStatus` | `open` `pending_approval` `in_progress` `on_hold` `done` `rejected` | — |
| `priority` | `TicketPriority` | `low` `medium` `high` `critical` | — |
| `category` | number (id) | existing category id | — |
| `assignee` | number (id) | existing user id | — |
| `team` | number (id) | existing team id | — |
| `from`, `to` | date `YYYY-MM-DD` | created_from / created_to | — |
| `sort` | enum | `priority` `created_at` `updated_at` | `created_at` |
| `order` | enum | `asc` `desc` | `desc` |
| `page` | number ≥ 1 | client-side page (research D2) | `1` |

Mapping to API: all except `page` pass through 1:1 to `list_tickets` query
params (`category`→`category_id`, `assignee`→`assigned_to`,
`team`→`team_id`, `from`→`created_from`, `to`→`created_to`); `page` is
applied in memory after filtering/sorting. **Keep all existing filter and
sort options — none may be dropped (spec FR-027).**

### `SimpleListQuery` (`/teams`, `/users`, `/categories`, `/approvals`)

| Param | Type | Default |
|---|---|---|
| `q` | string | — |
| any domain-specific toggle (e.g. `active` for teams/categories) | enum | domain default |
| `page` | number ≥ 1 | `1` |

Other lists adopt the grouped filter bar only "wherever they have more than
a basic search" (spec FR-027) — teams/users/categories get `q` (+ active
toggle where the list already renders one); approvals reuses `TicketListQuery`
status handling minus filters it does not offer today.

## 3. In-memory UI state (non-persisted)

| Model | Location | Shape | Lifetime |
|---|---|---|---|
| Toast queue | `ToastProvider` context | `{ id, kind: "success"\|"error", message }[]`; auto-evict 5 s | session |
| Modal state | local to each page (`useState<null \| EntityType>`) | which entity is open in create/edit modal | component |
| Theme/tokens | Tailwind config | static, no runtime theme switching in scope | build-time |

No localStorage/sessionStorage usage is introduced; a refresh intentionally
restores only what the URL expresses (spec assumption).

## 4. Consumed backend models (frozen, unchanged)

Reference only — see `frontend/src/api/schema.d.ts`; imported via
`src/api/client.ts` types. UI must not redeclare these shapes.

- `UserOut` (+ `role`, `team`), `TeamOut`, `CategoryOut`, `TicketOut`,
  `TicketHistoryOut`
- `SuperAdminDashboard`, `TeamLeaderDashboard`, `SupportMemberDashboard`,
  `TeamMemberDashboard` (+ `StatusCounts`, `TeamStat`, `MemberWorkload`,
  `PriorityBreakdown`, `ActivityFeedItem`)

Dashboard rendering maps these payloads to KPI tiles / charts verbatim —
**aggregation happens in the API, never recomputed in the UI** (guarantees
FR-019's tile↔table consistency by construction).

## 5. Formatting rules (spec FR-012/FR-013)

Implemented once in `frontend/src/lib/format.ts` (research D10):

| Function | Input | Output |
|---|---|---|
| `formatHours(v)` | number \| null \| undefined | ≤2-decimal string; `null`/`undefined`/NaN → `"—"`; values < 0.005 display `"0"` |
| `formatCount(v)` | number \| null \| undefined | integer string; empty → `"—"` |
| `formatPercent(v)` | 0–1 fraction | ≤1-decimal `%` string; empty → `"—"` |
| `formatDate(v)` | ISO datetime | locale date (+ time where list columns show it today) |

Validation rules from requirements: no `NaN`/`Infinity`/`undefined`/`null`
ever rendered; rounding is display-only (underlying values untouched).
