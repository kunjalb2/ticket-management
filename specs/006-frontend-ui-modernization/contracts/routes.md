# Contract: Route Table

Feature: `006-frontend-ui-modernization` · Date: 2026-11-01

The complete set of addressable URLs after this feature. This is the
user-facing routing contract (constitution Principle VIII): every path is
directly loadable, refresh-safe, and participates in browser history.
Paths are static-segment or `:id` parametrized — no optional segments, no
hash routing.

## Route definitions

| # | Path | View | Access (roles) | Query state |
|---|------|------|----------------|-------------|
| 1 | `/` | redirect → `/dashboard` | any signed-in | — |
| 2 | `/dashboard` | role-aware dashboard | all roles | — |
| 3 | `/tickets` | ticket list | all roles | `TicketListQuery` |
| 4 | `/tickets/new` | dedicated create form | all roles (server enforces create perms) | — |
| 5 | `/tickets/:id` | ticket detail (+ history, actions) | all roles; 404 → `NotFoundState` | — |
| 6 | `/approvals` | approvals queue (browse/act only) | `super_admin`, team leader of Support team | `TicketListQuery` subset |
| 7 | `/teams` | team list | `super_admin` | `SimpleListQuery` |
| 8 | `/teams/new` | reserved dedicated create route | `super_admin` | — |
| 9 | `/teams/:id` | team detail | `super_admin`; 404 → `NotFoundState` | — |
| 10 | `/users` | user list | `super_admin` | `SimpleListQuery` |
| 11 | `/users/:id` | user detail | `super_admin`; 404 → `NotFoundState` | — |
| 12 | `/categories` | category list (read-only for non-admin) | all roles | `SimpleListQuery` |
| 13 | `/categories/new` | reserved dedicated create route | `super_admin` | — |
| 14 | `/categories/:id` | category detail | all roles; 404 → `NotFoundState` | — |
| 15 | `/roster` | team roster | team leaders (incl. Support) | `SimpleListQuery` |
| 16 | `/profile` | my skill profile | members (matches current tab availability) | — |
| 17 | `*` | unknown URL → app-level not-found view | any | — |

Notes:
- `/teams/new` and `/categories/new` exist so the modal-vs-dedicated-route
  rule (constitution IX) has a home the moment any form grows complex; they
  may render the same form component as the modal initially.
- Create/edit for teams, users, categories, and quick ticket creation open
  as **modals** from their list/detail pages today (all current forms are
  single-step — spec assumption); ticket creation additionally has the
  dedicated route at #4 since it is the most likely form to grow.
- Route availability follows the verified `App.tsx` matrix; the **server
  remains the authority** — client guards are UX, not security.

## Behavioral contract (each row)

1. **Direct load / refresh**: navigating to the URL in a fresh tab with a
   valid session renders exactly that view (SC-001).
2. **Role violation**: forbidden role → access-denied view (or redirect to
   `/dashboard`); the forbidden view's content MUST NOT render (FR-004).
3. **Missing entity**: `:id` with no matching entity → shared not-found
   state with a link back to the section list (FR-005).
4. **Expired session**: any guarded URL without a session → login screen
   (existing behavior); after login the user lands on `/dashboard`.
5. **History**: standard pushState navigation; browser back/forward move
   between views; filter changes use replace when continuously edited
   (typing) and push on discrete selections (FR-006, research D3).
6. **Nav highlighting**: the shell's primary nav marks the active section
   for nested URLs (e.g. `/tickets/42` highlights "Tickets").
