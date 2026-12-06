# Ticket Management Constitution
<!-- Sync Impact Report
  Version change: 1.1.0 → 1.2.0
  Modified principles: n/a
  Added principles:
    - VIII. Routed, Refresh-Safe Pages
    - IX. Dedicated Create/Edit Flows
  Added sections: n/a
  Removed sections: n/a
  Related edits (part of this amendment):
    - React Router added under Technology Stack Requirements → Frontend
      (Principle VIII mandates URL routing, so the stack list must include it)
    - Quality gate 6 added to Development Workflow & Quality Gates covering
      Principles VIII and IX
  Follow-up TODOs: none
-->

## Core Principles

### I. Simplicity First
Every solution MUST start with the simplest design that satisfies the current
requirement. New abstraction layers, patterns, or dependencies MUST be justified
against the problem at hand; speculative generality (YAGNI) MUST be rejected in
review. A feature is complete when it is easy to understand, easy to delete, and
easy to extend — not when it anticipates every future need. If two designs solve
a problem equally well, the one with fewer moving parts MUST be chosen.

### II. Type Safety Everywhere
Type safety MUST be enforced end to end. Backend: Pydantic v2 models define all
request/response schemas and settings; SQLAlchemy 2.0 models use typed, mapped
columns; mypy (strict for application code) MUST pass with no suppressions
without an inline justification comment. Frontend: TypeScript MUST run with
`strict: true`; the `any` type MUST NOT appear in application code except where
an external boundary is explicitly documented. Inferred types from shared schemas
MUST be the single source of truth — hand-written duplicate type definitions
MUST NOT drift from the backend contract.

### III. Test-First Development (NON-NEGOTIABLE)
Tests MUST be written before implementation for every behavior added or changed.
The cycle is: write the failing test → verify it fails for the right reason →
implement minimally → refactor with tests green. Each backend principle in this
constitution MUST have at least one test exercising it. A bug fix MUST be
accompanied by a regression test that reproduces the bug before the fix. Code
without a corresponding test MUST NOT be merged.

### IV. Clean API Contract Between Layers
The HTTP API (documented by FastAPI's OpenAPI schema) is the ONLY contract
between the frontend and backend. Frontend code MUST NOT reach around it (no
direct database access, no duplicated business logic), and backend internal
details MUST NOT leak through the contract. Endpoint changes MUST keep the
OpenAPI schema in sync; breaking changes to existing endpoints MUST be called
out explicitly in review. Backend internals MUST follow the same boundary
discipline: route handlers depend on typed Pydantic schemas, never on raw
database rows crossing into responses.

### V. Async by Default, Scalable by Design
All backend I/O paths (HTTP handling, database access) MUST be async: FastAPI
async endpoints and SQLAlchemy 2.0 async sessions MUST be used throughout.
Blocking calls inside async paths MUST NOT be introduced without an explicit,
reviewed justification. Database schema changes MUST go through Alembic
migrations — hand-edited schemas or unversioned migration drift are prohibited.
Design decisions MUST consider horizontal scalability: no in-process state that
a second worker instance would break.

### VI. Simple, Transparent Data Flow
Data flow MUST follow a single readable path per feature: request schema
validation → typed service/repository logic → SQLAlchemy models → response
schema. Each step SHOULD be independently comprehensible without reading the
others. Layers MUST be separated by explicit typed boundaries (Pydantic v2
schemas at the edges, SQLAlchemy 2.0 models at persistence), but indirection
that adds no type safety, testability, or clarity MUST be removed.

### VII. AI-Assisted Decisions Require Human Override
Any AI-generated recommendation (e.g., ticket assignment, priority suggestion)
MUST be advisory only: the system MUST NOT treat an AI recommendation as final
or enforce it without human confirmation. A human with the appropriate role
MUST retain the ability to override the recommendation at any point in the
workflow. Every override MUST be recorded in the audit log together with the
original AI recommendation (including, where feasible, the recommendation's
inputs and version) so the decision is fully traceable. Reviews of features
involving AI recommendations MUST verify: (a) recommendations cannot be
auto-applied without a human-in-the-loop step, and (b) overrides are auditable.

### VIII. Routed, Refresh-Safe Pages
Every primary application view (Dashboard, Tickets, Approvals, Teams, Users,
Categories, and every entity detail view) MUST have its own URL route via
React Router. Refreshing the browser or opening a shared URL MUST land the
user on the same view and state — never reset to a default tab or landing
page. Tab-only or in-page client-side navigation without URL synchronization
MUST NOT be used for primary views; view identity lives in the URL, not in
component state. Filters or selections that meaningfully define the view's
state SHOULD be reflected in the URL (e.g., query parameters) where practical.
Rationale: deep links, browser refresh, and URL sharing are baseline user
expectations; state trapped in client-side tabs makes views unshareable and
fragile.

### IX. Dedicated Create/Edit Flows
Creation and editing of any entity MUST happen in a modal dialog (for quick,
simple forms) or on a dedicated route/page (for complex or multi-step forms).
Create/edit forms MUST NOT be rendered inline above or inside a list/table
view. List views MUST stay focused on browsing, filtering, and bulk actions;
they MUST NOT double as data-entry surfaces. Rationale: keeping data entry out
of list views preserves scannability, prevents accidental coupling between
form state and list state, and gives every entity a consistent, predictable
editing UX.

## Technology Stack Requirements

The stack below is fixed by this constitution; substitutions require an
amendment (see Governance).

**Backend**
- Python with FastAPI, async endpoints throughout
- Pydantic v2 for settings, validation, and all API schemas
- SQLAlchemy 2.0 with async engine/sessions as the ORM
- MySQL as the relational database
- Alembic for all schema migrations
- pytest (with pytest-asyncio) as the test framework

**Frontend**
- React with TypeScript (strict mode)
- Vite as the build tool and dev server
- Use Tailwind for Styling and Best UI and UX
- React Router for all URL routing (Principle VIII)
- TanStack Query for all server-state management (caching, invalidation,
  refetching); ad-hoc `useEffect` fetch loops MUST NOT be used for server state

**Boundary rules**
- The frontend MUST consume the API via typed clients derived from or consistent
  with the OpenAPI contract (Principle IV)
- Configuration MUST be environment-driven via typed Pydantic settings; secrets
  MUST NOT be committed to source control

## Development Workflow & Quality Gates

All changes MUST pass these gates before merge:

1. **Tests written first**: failing tests exist for the new behavior and pass
   after implementation (Principle III).
2. **Type checks pass**: mypy (backend) and `tsc --noEmit` (frontend) clean.
3. **Migrations complete**: any schema change ships with a reviewable Alembic
   migration that upgrades and downgrades cleanly.
4. **Contract verified**: API changes are reflected in the OpenAPI schema and
   frontend types; breaking changes are explicitly flagged in review.
5. **Simplicity review**: a reviewer MUST be able to justify every new
   dependency, abstraction, and file against Principle I.
6. **Routing and form-flow review**: frontend changes that add or alter a
   primary view MUST verify the view is URL-routed and refresh-safe
   (Principle VIII), and that create/edit flows render in a modal or on a
   dedicated route — never inline in a list (Principle IX).

Test layout SHOULD mirror source layout. Integration tests MUST cover each API
endpoint at least once (happy path + one error path). Features involving AI
recommendations MUST additionally include tests proving the override path is
auditable (Principle VII). Frontend features MUST include component tests
covering routed view identity and refresh behavior for new primary views
(Principle VIII).

## Governance

This constitution is the highest-authority development document for this
project. In any conflict between this document and other practices, plans, or
individual preferences, this document wins.

- **Amendments** MUST be proposed as a written change to this file, state the
  rationale, and increment the version per semver: MAJOR for removal or
  redefinition of a principle, MINOR for new principles or materially expanded
  guidance, PATCH for clarifications and wording.
- **Compliance review**: every spec, plan, and code review MUST verify
  compliance with the Core Principles; `speckit-analyze` and `speckit-checklist`
  outputs SHOULD reference the relevant principle numbers.
- **Exceptions** to any principle MUST be recorded in the relevant spec or plan
  with the reason, and MUST be revisited if the underlying constraint changes.
- Runtime development guidance lives in the spec-kit artifacts (`spec.md`,
  `plan.md`, `tasks.md`) generated per feature; those artifacts MUST NOT
  contradict this constitution.

**Version**: 1.2.0 | **Ratified**: 2026-10-30 | **Last Amended**: 2026-11-01
