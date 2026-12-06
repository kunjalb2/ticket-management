# Research: Ticket Lifecycle

**Feature**: `003-ticket-lifecycle` | **Date**: 2026-10-30

Resolves every design unknown for the ticket lifecycle against the existing
001/002 codebase and the constitution. Each decision records what was chosen,
why, and what was rejected. The spec left no `[NEEDS CLARIFICATION]` markers;
all items below are implementation-level unknowns the spec deliberately left
open.

## D1 — Who is the "designated approver"?

**Decision**: The designated approver is the set of Team Leaders currently
leading the team named **"Support"** (case-insensitive), resolved through the
existing `team_leaders` junction. No new configuration table or setting.

**Rationale**: The spec routes approvals to "the leader of the team tied to
that category, or a configurable Support Team Leader". 002's categories carry
no team tie, so the tie-based branch is dormant by construction; the only
live branch is the Support Team Leader. Making the designation "whoever leads
the Support team" means Super Admins configure it through the *existing*
team-leadership management UI from 001 — zero new admin surface, which is
exactly what "configurable" requires (Constitution I: no moving parts beyond
the current requirement). `skill_profile_service` already identifies the
Support team by case-insensitive name (`SUPPORT_TEAM_NAME = "Support"`), so
this extends an established convention rather than inventing a new mechanism.

**Alternatives considered**:
- A `settings` table with `support_team_leader_id` — rejected: duplicates
  leadership state the `team_leaders` junction already manages, and drifts
  when leadership changes.
- A `category_team` link table now, dormant until a future spec — rejected:
  speculative generality (Constitution I, YAGNI); the spec explicitly lists
  the category-team tie as a future specification's job.
- Per-category approver column on `categories` — rejected: changes 002's
  schema for a routing rule 002 deliberately does not model.

**Consequence**: If the Support team has zero leaders, approvals fail with a
clear configuration error ("no designated approver is configured") rather
than silently stalling — surfaced as a 409 on approve/reject attempts and a
visible notice on the approvals queue.

## D2 — How is history immutability enforced?

**Decision**: Three reinforcing layers, no DB triggers:
1. The `TicketHistory` model exposes **no update/delete service functions** —
   `ticket_service` only ever `add()`s rows inside the same transaction as
   the action they record.
2. The model has **no `updated_at`** (plain `created_at` only) and no
   mutable-field semantics; Pydantic read schema is response-only.
3. Integration tests assert that no endpoint can alter an entry and that the
   audit rows exist after each action (FR-022, SC-004).

**Rationale**: The realistic threat is an accidental future code path, not a
DBA. Making the append-only shape structural (service API + schema) is
simple, testable, and sufficient; DB-level grants/triggers add ops machinery
the constitution's simplicity gate won't justify (Constitution I).

**Alternatives considered**:
- MySQL triggers blocking UPDATE/DELETE on `ticket_history` — rejected:
  hides the invariant in the DB where tests can't see it; the service-level
  guarantee plus tests cover the code paths that exist.
- Event-sourcing (history as the sole source of truth, ticket state derived)
  — rejected: a full replay engine is far more machinery than one mutable
  ticket row plus an append log (Constitution I).

## D3 — How is the state machine represented and enforced?

**Decision**: A dedicated `ticket_state_machine.py` module holding one
`TRANSITIONS` constant — a mapping of `TicketStatus → frozenset of
legal successor TicketStatus values` — exactly the seven legal edges from FR-018:

```text
PENDING_APPROVAL → OPEN          (approve)
PENDING_APPROVAL → REJECTED      (reject)
OPEN → IN_PROGRESS
IN_PROGRESS → ON_HOLD
ON_HOLD → IN_PROGRESS
IN_PROGRESS → DONE
ON_HOLD → DONE
```

plus pure helpers: `assert_transition(current, target)` (raises a
`ValueError` naming the legal successors) and `legal_next(current)`. The
service calls the helper inside every locked transaction; the API error
message quotes `legal_next(current)` so users always see the legal moves
(SC-003). DONE and REJECTED map to empty frozensets — terminal by
construction, not by special-case `if`s.

**Rationale**: A constant table is data, testable exhaustively in one unit
test (every ordered pair of the six statuses), and impossible to drift from
FR-018 because it *is* FR-018. Special-case conditionals scattered in the
service would be harder to audit. Approval/rejection are modeled in the same
table (not as separate flag logic) so the machine stays the single authority.

**Alternatives considered**:
- A third-party state-machine library — rejected: new dependency for seven
  edges (Constitution I, complexity gate).
- DB CHECK constraints enumerating (from, to) pairs — rejected: the DB
  can't know the actor, so it can't enforce FR-019's role rules anyway;
  validation belongs in the service transaction.
- Storing transitions as rows in a table — rejected: constant data in code
  is simpler and migration-free.

## D4 — How are concurrent conflicting actions handled?

**Decision**: Every mutating service function
(approve/reject/assign/change_status) begins its transaction with
`SELECT ... FOR UPDATE` on the ticket row (`select(Ticket).where(...).with_for_update()`),
re-reads status, validates, then writes the change + history entry in the
same committed transaction.

**Rationale**: The spec's edge case demands exactly one of two conflicting
actions wins with no duplicate or partial history. Row-level locking at the
first DB touch serializes mutations on the same ticket while leaving
different tickets independent — no in-process state (Constitution V:
safe behind multiple workers). The re-validation *inside* the lock closes
the check-then-act race that a plain read would leave.

**Alternatives considered**:
- Optimistic concurrency (version column + retry) — rejected: for an
  internal tool with rare conflicts, pessimistic locking is one line and
  cannot fail the request with a retry protocol; optimistic versioning adds
  a column, 409 semantics, and client retry logic.
- Application-level mutex — rejected: in-process state, breaks with a second
  worker (Constitution V violation).

## D5 — How are status/priority/event-type values stored?

**Decision**: Native MySQL ENUM columns backed by Python `str` enums
(`TicketStatus`, `TicketPriority`, `HistoryEventType`), exactly the
`UserRole` pattern in `models/base.py` / `models/user.py`. The same enums are
the single source of truth for Pydantic schemas (Constitution II).

**Rationale**: Consistent with the existing schema; native enums make illegal
values unrepresentable at the storage layer for free; `str` enums serialize
cleanly through Pydantic into readable JSON (`"pending_approval"`).

**Alternatives considered**:
- VARCHAR + app-level validation — rejected: allows garbage rows via any
  bypassing path; the existing codebase precedent is native enums.
- Integer codes — rejected: unreadable in queries and history dumps.

## D6 — Who can see which tickets (list/detail/history visibility)?

**Decision**:
- **Super Admin**: all tickets.
- **Support Team Leader** (leader of the Support team, research D1): all
  tickets — they own the approval queue and assignment.
- **Everyone else**: only tickets they created or are assigned to.
Ticket detail and history inherit the same visibility rule (FR-024's "every
user who can see that ticket"). The approver's pending queue is
`GET /api/tickets?status=pending_approval`, which the visibility filter
already scopes correctly for each role.

**Rationale**: FR-025 requires creators to always see their own ticket
(including REJECTED + reason); FR-026 requires the approver to see the queue
and Super Admin to see all; the assignee obviously needs their work items.
"Created-or-assigned" for everyone else is the smallest rule satisfying all
three without inventing a sharing model nobody asked for (Constitution I).

**Alternatives considered**:
- Everyone sees all tickets — rejected: leaks other teams' work to every
  member; the spec's FR-024/FR-026 language implies scoped visibility.
- Team-scoped visibility (members see their team's tickets) — rejected: the
  spec never ties tickets to the creator's team (the category decides
  routing), so team scoping has nothing well-defined to scope by.

## D7 — Assignment seam for the future AI spec (FR-016, Constitution VII)

**Decision**: One service operation, `assign_ticket(db, ticket, assignee,
actor)`, which validates workable status + active Support membership,
writes the row, and appends the history entry. Any future automated
selection lives entirely *upstream* of this call: it may propose an assignee,
but a human actor with assign permission must invoke the same endpoint (or a
future accept-recommendation endpoint that still records a human actor) —
the recommendation can never be auto-applied (Constitution VII), and every
override/proposal comparison lands in the same history format.

**Rationale**: Keeps this spec free of AI code while guaranteeing the plug-in
point exists; the human-in-the-loop and audit properties are structural, not
promissory.

**Alternatives considered**:
- An `assignment_strategy` plugin interface now — rejected: speculative
  abstraction for a spec that doesn't exist (Constitution I); a single
  function is already the seam.

## D8 — Migration strategy

**Decision**: Single migration `0003_create_tickets.py` creating `tickets`
and `ticket_history` (history FK → tickets, both FKs to `users` and
`categories`), with a working downgrade dropping history first. Native enums
created in MySQL via SQLAlchemy's `Enum(native_enum=True)` as in 001/002.

**Rationale**: One feature, one migration — matches 0001/0002 granularity and
the Constitution V gate (clean up *and* down).

**Alternatives considered**: none worth recording.

## D9 — Timestamps and actor identity

**Decision**: `created_at` columns are `DateTime` with `server_default=func.now()`
(naive UTC, matching the existing 001/002 models — `TimestampMixin` for
`tickets`; a plain `created_at` column for `ticket_history`, which has no
`updated_at`, research D2). Actors are stored as `actor_id` FKs; responses
serialize the actor's id, full name, and role (no new join surface beyond the
existing selectin relationships).

**Rationale**: Consistency with every existing table; history entries are
immutable so server-generated creation time is the only time they need.

**Alternatives considered**: timezone-aware columns — rejected here for
consistency with the shipped schema; revisiting globally is a cross-cutting
change outside this spec.

## D10 — Who may create tickets, and self-approval

**Decision**: Any authenticated user may create a ticket (FR-001 explicitly
includes leaders/admins acting as requesters); creation always lands in
PENDING_APPROVAL when the category's flag is true — including when the
creator *is* a designated approver (spec User Story 1, scenario 6), and the
creator is then barred from deciding their own ticket (FR-008). With
multiple Support leaders, any leader other than the creator may decide.

**Rationale**: Direct transcription of the spec; the self-approval ban is a
service-level check, tested in the role matrix.

**Alternatives considered**: exempting leaders from approval on their own
tickets — rejected: contradicts spec scenario 6 explicitly.
