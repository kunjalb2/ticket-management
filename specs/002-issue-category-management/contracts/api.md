# HTTP API Contract: Issue Category Management

**Feature**: `002-issue-category-management` | **Date**: 2026-10-30

The authoritative contract for frontend↔backend interaction
(Constitution IV). The live OpenAPI schema at `/openapi.json` is generated
from this design; the frontend's TypeScript types are regenerated from that
schema (`npm run generate-api`). Auth, error, and role conventions are
identical to `specs/001-user-team-management/contracts/api.md`.

**Conventions**

- Base path: `/api`
- Auth: session cookie (001 research D1). 401 = not signed in / session
  invalid; 403 = signed in but insufficient role (FR-012).
- Errors: `{ "detail": string }` with appropriate 4xx status.
- Every endpoint validates role server-side; client-side hiding of UI is
  convenience only.

## Types

`Category`:

```json
{
  "id": 1,
  "name": "Bug",
  "description": "Defects in shipped functionality",
  "needs_approval": true,
  "is_active": true
}
```

## Endpoints

### POST /api/categories

Role: `super_admin` (FR-012).

Request: `{ "name": string (required, 1–80 after trim), "description"?: string (≤500), "needs_approval"?: boolean (default false) }`

- 201: `Category` (created active — FR-005 assumption)
- 409: duplicate name, case/whitespace-insensitive, including names held by
  deactivated categories (FR-004, FR-010) — `"  bug  "` collides with `"Bug"`
- 422: validation failure (blank/too-long name, over-long description)

### GET /api/categories

Any authenticated user (FR-011). Query: `?include_inactive=bool (default false)`.

- 200: `Category[]` — active categories only, ordered by name. Staff view
  for future ticket selection (FR-009).
- With `include_inactive=true`: role `super_admin` required (research D4) —
  the admin screen's list including deactivated rows. 403 otherwise.

### GET /api/categories/{category_id}

Any authenticated user.

- 200: `Category` — resolves **inactive categories too** (FR-008, SC-003);
  this is the retrieval path the ticket workflow uses to read
  `needs_approval` by ID (SC-002, research D6).
- 404: no category with that ID (never a defaulted flag for unknown IDs —
  spec edge case).

### PATCH /api/categories/{category_id}

Role: `super_admin`.

Request: any of `{ "name"?, "description"?, "needs_approval"? }`. Absent
fields are left unchanged; explicit `"needs_approval": false` sets false
(FR-007 — absent is never conflated with false; research D3).

- 200: `Category`
- 409: renamed to a name held by any other category, active or not (FR-004)
- 404
- 422: validation failure

### POST /api/categories/{category_id}/deactivate
### POST /api/categories/{category_id}/reactivate

Role: `super_admin`. 200: `Category`. Both are idempotent — deactivating an
inactive or reactivating an active category returns 200 with no change
(research D7). Deactivation removes the category from the staff-facing active
list (FR-009) but leaves the row fully resolvable by ID (FR-008); 404 for
unknown IDs.

## Role matrix (integration-test coverage)

| Endpoint | super_admin | team_leader | team_member | unauthenticated |
|---|---|---|---|---|
| POST /api/categories | 201 | 403 | 403 | 401 |
| GET /api/categories | 200 (active; +inactive with flag) | 200 (active only) | 200 (active only) | 401 |
| GET /api/categories?include_inactive=true | 200 | 403 | 403 | 401 |
| GET /api/categories/{id} | 200 (any state) | 200 (any state) | 200 (any state) | 401 |
| PATCH /api/categories/{id} | 200 | 403 | 403 | 401 |
| POST .../deactivate | 200 | 403 | 403 | 401 |
| POST .../reactivate | 200 | 403 | 403 | 401 |

Each endpoint's integration tests cover the happy path plus at least one
error path (Constitution III: integration tests cover each endpoint at least
once — happy + one error path).
