# Research: Issue Category Management

**Feature**: `002-issue-category-management` | **Date**: 2026-10-30

Resolves all technical unknowns for the plan. The stack is fixed by the
constitution and already installed by 001; every decision below is a
within-stack choice. No NEEDS CLARIFICATION items remain from the spec —
all open points here were settled as design decisions consistent with the
spec's assumptions.

## D1: Deactivation mechanism — `is_active` flag on the category row, never a delete

**Decision**: `categories` table carries `is_active BOOLEAN NOT NULL DEFAULT
TRUE`. Deactivate/reactivate flip the flag. No DELETE endpoint, no cascade,
no archive table.

**Rationale**: FR-008 requires references from future tickets to stay
resolvable by ID indefinitely; the row must never disappear. The ticket spec
(future) will hold a plain FK to `categories.id` — deactivation severs
nothing. This mirrors exactly how `teams` deactivation already works in 001,
so there is one pattern in the codebase (Principle I, VI).

**Alternatives considered**: soft-delete timestamp column (`deleted_at`) —
equivalent expressiveness but adds nullable-semantics to every query for no
current benefit; separate archive/history table — speculative generality
(YAGNI, Principle I).

## D2: Name uniqueness — trim at the Pydantic edge, case-insensitivity via MySQL collation + service check

**Decision**: `CategoryCreate`/`CategoryUpdate` schemas strip leading/trailing
whitespace from `name` before validation (so `"  Bug  "` and `"Bug"` collide
by construction). Uniqueness is enforced by a UNIQUE index on `name` (MySQL
`utf8mb4_0900_ai_ci` default collation is case- and accent-insensitive, the
same mechanism `teams.name` already uses) plus an explicit service-level
check that returns a meaningful 409 before hitting the constraint. The index
covers active **and** deactivated rows — deactivated categories reserve their
names (FR-004, FR-010).

**Rationale**: FR-004 demands case/whitespace-insensitive uniqueness across
all categories including deactivated ones. Trimming at the schema edge means
no stored value can ever carry surrounding whitespace, so the DB constraint
alone is then sufficient — the service check exists only to return a clean
409 instead of an IntegrityError (the same two-layer approach
`team_service.create_team` uses).

**Alternatives considered**: case-sensitive binary collation + LOWER()
queries — more code for a rule the collation already gives us; application-
only uniqueness without a DB constraint — spec requires the invariant to hold
even under concurrent admins; a generated normalized-name column — needless
since trimming happens before storage.

## D3: "Needs Approval" flag semantics — explicit boolean, default false, PATCH distinguishes absent vs false

**Decision**: `needs_approval: bool` column, `NOT NULL DEFAULT FALSE`.
`CategoryCreate.needs_approval` defaults to `False` when omitted (FR-005).
`CategoryUpdate.needs_approval` is `bool | None` — `None` (field absent from
the JSON body) means "leave unchanged", explicit `false` sets it to false
(FR-007: absent is never conflated with false on update). Pydantic v2 handles
this natively via `model_fields_set`-free simple `| None` sentinel because the
service only applies fields that are not `None`.

**Rationale**: FR-007 forbids conflating "flag absent" with "flag false" when
saving. A plain `bool` on the update schema would make it impossible to ever
set the flag back to false; `bool | None` with None-means-unchanged is the
minimal fix and matches the `TeamUpdate` pattern already in `app/schemas/team.py`.

**Alternatives considered**: JSON Patch-style operations — over-engineered for
four optional fields (Principle I); separate PUT-replace endpoint — loses the
partial-update convenience 001 established.

## D4: Read visibility — active list for everyone, inactive rows visible to Super Admin in the list but by-ID always resolves

**Decision**:
- `GET /api/categories` — any authenticated user; returns **active**
  categories only (FR-011).
- `GET /api/categories?include_inactive=true` — Super Admin only; used by the
  admin screen to find and reactivate deactivated categories (403 for other
  roles rather than silently filtering, so the UI state is never ambiguous).
- `GET /api/categories/{id}` — any authenticated user; resolves **active and
  inactive alike** (FR-008, SC-003: historical ticket displays and the future
  ticket workflow read the flag by ID regardless of the category's current
  state). 404 only when the ID does not exist.

**Rationale**: The spec splits visibility deliberately: the *selection list*
is staff-facing and active-only (FR-009), while *reference resolution* must
survive deactivation for everyone (FR-008). Making include_inactive a
Super-Admin-gated query parameter keeps one endpoint instead of an extra
admin-only listing route (Principle I).

**Alternatives considered**: two endpoints (public list + admin list) — a
fifth route for what a role-gated query param does; hiding inactive rows by
ID from non-admins — would break FR-008 for historical ticket views rendered
for regular members.

## D5: Auth & role enforcement — reuse 001's dependencies unchanged

**Decision**: All five endpoints use the existing `get_current_user` /
`require_role(UserRole.super_admin)` dependencies from
`app/core/dependencies.py`. No new auth code, no changes to 001 modules
(except registering the router in `main.py`).

**Rationale**: FR-012/FR-013 are the same enforcement requirements 001's
FR-012/FR-018 already implement and test; `require_role` is the single
auditable enforcement point (001 research D8). Duplicate-free by construction.

**Alternatives considered**: none worth recording — reusing the existing
mechanism is strictly simpler.

## D6: Ticket-workflow read path — the by-ID GET is the contract the ticket spec will consume

**Decision**: `GET /api/categories/{category_id}` returning
`{ id, name, description, needs_approval, is_active }` is the designated
retrieval path for the future ticket workflow ("given a category ID, is
approval needed?"). It works for inactive categories, and SC-002 (100%
fidelity of the flag by ID) is tested directly against it.

**Rationale**: The success criterion demands the setting be retrievable by
category ID for use in the ticket workflow; exposing it as part of the normal
read contract keeps the future spec free of special-case reads. The service
will also expose `get_category(db, id) -> Category` for internal (same-process,
future ticket-service) use without an HTTP round-trip — same function the
router uses.

**Alternatives considered**: a dedicated `/api/categories/{id}/approval`
micro-endpoint — redundant field projection of the same row (Principle I);
denormalizing the flag onto future ticket rows at creation time — that is a
ticket-spec decision (in-flight tickets after a flag flip are explicitly out
of scope in spec.md's edge cases).

## D7: Idempotent deactivate/reactivate — second call succeeds without change

**Decision**: `POST /api/categories/{id}/deactivate` on an already-inactive
category returns 200 with the unchanged category (and likewise reactivate on
an active one), instead of 409/422.

**Rationale**: The spec's edge case leaves this to design ("idempotent … no
error" is the listed acceptable behavior) and idempotency makes the admin UI
and any future automation simpler — retrying a request is always safe
(Principle I: fewest moving parts).

**Alternatives considered**: 409 "already inactive" — forces clients to
special-case a no-op; rejected as friction without benefit.

## D8: Concurrent edit conflict handling — last confirmed write wins, no locking

**Decision**: No optimistic-locking/version column. Two admins editing the
same category concurrently: both writes commit; the later commit wins; no
duplicate row can ever be created (unique name index + PK updates).

**Rationale**: The spec's edge case explicitly accepts last-write-wins, and
the admin population is 1–2 people (001 assumption). A version column would
add a migration, schema field, and 409-retry UX for a conflict that is
practically unobservable (Principle I / YAGNI).

**Alternatives considered**: SQLAlchemy `version_id_col` optimistic locking —
rejected per above; SELECT ... FOR UPDATE row locks — unnecessary for
last-write-wins semantics.

## D9: Frontend surface — one admin screen reusing the TeamsPage shape; staff needs no screen in this feature

**Decision**: A single `CategoriesPage` under
`frontend/src/features/categories/` (TanStack Query mutations + generated
types), routed for all signed-in users but with create/edit/deactivate
controls rendered only for Super Admins — the server enforces regardless
(FR-012 convenience-only client restrictions). Staff members see the active
category list read-only, which is all FR-011 requires; ticket-creation
category pickers belong to the future ticket spec.

**Rationale**: SC-001 requires creating five categories "through the
application interface", so admin UI is in scope; FR-011 requires staff
read-access, which the same screen satisfies. Mirroring `TeamsPage` keeps one
table-plus-form idiom in the codebase.

**Alternatives considered**: separate admin-only route — adds routing/auth
duplication for a screen that degrades gracefully by role; skipping UI and
requiring API calls — violates SC-001.
