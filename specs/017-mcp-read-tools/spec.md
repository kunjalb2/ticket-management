# Feature Specification: MCP Ticket Tools Server (Read + Create)

**Feature Branch**: `017-mcp-read-tools`

**Created**: 2026-12-18

**Status**: Draft

**Input**: User description: "MCP read-tools server (learning exercise): a server exposing 3 read-only tools over existing ticket domain logic — search_tickets(query, status?, priority?, limit), get_ticket(ticket_id) with comments/history, team_workload() (leader-scoped open tickets per assignee + stale tickets). Direct access reusing existing models + services, per-user identity via configuration, no changes to existing APIs, no migrations, read-only (no write tools)."

## Clarifications

### Session 2026-12-18

- Q: How should the write tool be gated before it actually creates a ticket? → A: Client-approval gate — the tool executes when the user approves the tool call in their AI client; the server stays stateless (no pending-draft tracking).
- Q: Besides ticket creation, which other write operations should the write surface include? → A: Ticket creation only.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Look up a specific ticket in full (Priority: P1)

A developer is working inside an MCP-capable AI client (e.g., Claude Desktop / Claude Code) connected to this server. They ask the assistant "what's the story on ticket 42?" The assistant invokes the ticket-lookup tool and receives the ticket's current state (status, priority, participants, awaiting-response state), its complete comment thread, and its recent history — everything needed to answer follow-up questions without the developer ever opening the web application.

**Why this priority**: Single-ticket lookup is the core value of the exercise — it proves the integration end to end (identity → visibility scoping → rich detail) and is the tool most likely to be used in practice.

**Independent Test**: Can be fully tested by invoking the lookup tool for a known ticket under an identity that may view it and verifying the response contains status, priority, comments, and history; delivers one-request ticket comprehension.

**Acceptance Scenarios**:

1. **Given** an identity with view access to ticket 42, **When** the lookup tool is called with `42`, **Then** the response contains the ticket's status, priority, creator and assignee, its comment thread, and its history entries.
2. **Given** an identity whose role/team does not grant view access to ticket 42, **When** the lookup tool is called with `42`, **Then** the outcome is indistinguishable from a lookup of a nonexistent ticket (no existence leak).
3. **Given** any identity, **When** the lookup tool is called with a ticket id that does not exist, **Then** a not-found outcome is returned.

---

### User Story 2 - Search tickets conversationally (Priority: P2)

The developer asks "show me all critical tickets stuck in progress." The assistant invokes the search tool with a status filter and priority filter, and receives a bounded, scoped list of matching tickets with enough per-ticket summary (id, status, priority, assignee, last activity) for the conversation to continue.

**Why this priority**: Search turns the assistant from a page-per-ticket viewer into a genuine triage partner; it depends on nothing from the other stories beyond shared identity/scoping.

**Independent Test**: Can be fully tested by seeding tickets across statuses/priorities and verifying filtered search returns only matching, visible tickets within the result cap; delivers conversational ticket triage.

**Acceptance Scenarios**:

1. **Given** tickets in multiple statuses and priorities, **When** search is called with `status=in_progress, priority=critical`, **Then** only in-progress critical tickets visible to the identity are returned.
2. **Given** a free-text query matching ticket content, **When** search is called with that query, **Then** matching visible tickets are returned; no invisible ticket is ever included.
3. **Given** more matching tickets than the result cap, **When** search is called, **Then** at most the cap is returned together with an indication that more exist.
4. **Given** no matching tickets, **When** search is called, **Then** an empty result set is returned (not an error).

---

### User Story 3 - Leader's team workload overview (Priority: P3)

A team leader asks their assistant "who's overloaded and what's gone quiet?" The assistant invokes the workload tool and receives open tickets grouped per assignee plus a stale-ticket list (staleness defined consistently with the existing escalation thresholds). The answer arrives in one tool call instead of several searches.

**Why this priority**: Highest-value question but the narrowest audience (leaders/admins only); it composes rules that already exist rather than introducing new ones, so it ships last.

**Independent Test**: Can be fully tested by seeding tickets for several assignees under a leader identity and verifying per-assignee grouping and staleness classification; delivers a one-call workload answer.

**Acceptance Scenarios**:

1. **Given** a leader identity and tickets assigned to several members, **When** the workload tool is called, **Then** open tickets are grouped per assignee with counts and per-ticket summaries.
2. **Given** a leader identity and an actionable ticket untouched beyond its priority's staleness threshold, **When** the workload tool is called, **Then** that ticket appears in the stale list with its age.
3. **Given** a member identity (not leader/admin), **When** the workload tool is called, **Then** access is denied — the workload view is leader/admin-only, matching the existing dashboard/escalation rule.

---

---

### User Story 4 - Create a ticket from the conversation (Priority: P2)

While triaging, the developer says "log this as a ticket for the backend team." The assistant collects the description, category, and priority, calls the creation tool, and — after the developer approves the tool call in their AI client — the ticket is created exactly as if it had been submitted through the application UI, with the same validation, history, and audit trail.

**Why this priority**: It is the only write capability and the feature's proof that the tool surface can safely cross the read/write boundary by composing the existing creation path rather than adding a new one; it depends only on the shared identity mechanism, so it can ship independently of the workload view.

**Independent Test**: Can be fully tested by invoking creation with valid and invalid field sets and verifying identical outcomes (ticket + audit row created, or structured validation error, nothing partial) to a UI submission under the same identity.

**Acceptance Scenarios**:

1. **Given** a valid description, category, and priority, **When** the creation tool is invoked and approved, **Then** a ticket is created as the configured identity with the same history and audit entries a UI submission would produce.
2. **Given** an invalid or missing required field, **When** the creation tool is invoked, **Then** a structured validation error is returned and no ticket, history, or partial record is written.
3. **Given** a category value that matches no active category, **When** the creation tool is invoked, **Then** a structured error names the problem and nothing is created.

### Edge Cases

- What happens when the configured identity does not correspond to any user, or the user is inactive? The server MUST fail closed: no tool returns data; each reports explicit unavailability.
- What happens when the database is unreachable? Tools return a structured, machine-readable error promptly rather than hanging or crashing the server.
- What happens when search receives an invalid status or priority value? The tool rejects the input with a clear validation message rather than silently ignoring the filter.
- What happens when search receives a limit beyond the allowed maximum? The value is clamped (or rejected, per plan) — never an unbounded query.
- What happens when a ticket has no comments or no history? The lookup response returns empty collections, not errors.
- What happens when a leader's team has no tickets? The workload response returns empty groups / zero counts, not an error.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The server MUST expose a ticket-lookup tool that, given a ticket identifier, returns the ticket's status, priority, creator, assignee, awaiting-response state, comment thread, and history entries.
- **FR-002**: The lookup tool MUST apply the same ticket-visibility rules as the existing application; a ticket outside the identity's scope MUST produce the same outcome as a nonexistent ticket (indistinguishable not-found).
- **FR-003**: The server MUST expose a search tool accepting an optional free-text query, optional status filter, optional priority filter, and an optional result cap (bounded default when omitted), returning scoped ticket summaries.
- **FR-004**: Search results MUST be limited to tickets visible to the configured identity — never broader than the application's own scoping.
- **FR-005**: The server MUST expose a team-workload tool returning open tickets grouped per assignee plus stale actionable tickets, where staleness thresholds and "actionable" definitions reuse the existing escalation logic — no divergent reimplementation.
- **FR-006**: The workload tool MUST be available only to leader and admin identities; member identities MUST be denied.
- **FR-007**: The server MUST resolve a single user identity from configuration at startup; if the identity is missing, unknown, or inactive, all tools MUST fail closed with explicit unavailability (no data access).
- **FR-008**: All tools except the ticket-creation tool (FR-012) MUST be strictly read-only: no tool may modify or delete any record.
- **FR-012**: The server MUST expose a ticket-creation tool that creates a ticket as the configured identity by going through the existing creation path — identical field validation, history, and audit trail as a ticket created in the application UI.
- **FR-013**: The human confirmation gate for creation is the client-side tool-approval prompt; the server MUST remain stateless — no pending-draft storage, no separate confirm step, and an approved-but-failed creation MUST leave no partial state.
- **FR-009**: Tool failures (e.g., datastore unavailability) MUST surface as structured, machine-readable error outcomes within a bounded time — never silent hangs or server crashes.
- **FR-010**: Visibility, scoping, and staleness rules MUST be composed from the existing domain services — the server MUST NOT duplicate or fork business rules.
- **FR-011**: The existing application's interfaces and data schema MUST be unchanged: no new or altered application endpoints, no database migrations.

### Key Entities *(include if feature involves data)*

- **Ticket**: The work item being looked up/searched; attributes of interest: status, priority, creator, assignee, timestamps, awaiting-response state.
- **Comment / History entry**: The ticket's conversation and immutable audit trail, included in lookup responses.
- **User (identity)**: The single configured identity under which all tools operate; determines role (member/leader/admin) and ticket visibility scope.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A user can obtain the complete picture of a specific ticket — state, conversation, and history — in a single tool call, without opening the web application.
- **SC-002**: Search over the current data volume returns scoped results in under 2 seconds, fast enough to feel conversational.
- **SC-003**: Read tools provably mutate nothing; ticket creation through the write tool produces exactly one new ticket with the same audit trail as a UI creation and no other side effects — all verified by tests against a seeded datastore.
- **SC-004**: Access scoping is identical to the web application: automated tests demonstrate members cannot retrieve out-of-scope tickets through any tool, and leaders see the same scope the dashboard shows.
- **SC-005**: A misconfigured or inactive identity yields zero data access (fail-closed verified by test).
- **SC-006**: A developer with a running application backend can connect an MCP-capable AI client and complete the ticket-lookup flow within 10 minutes, following the feature's setup documentation.

## Assumptions

- This is a personal, developer-machine learning exercise: the server binds to ONE configured identity (not interactive per-request login). Real multi-user MCP authentication is explicitly out of scope and noted as future work.
- The server runs alongside the existing application, against the same datastore, reusing its models and services directly (no HTTP hop, no duplicated query logic).
- Read tools are read-only by design; ticket creation is the single write operation (clarified in Session 2026-12-18) — it crosses the read/write boundary by composing the existing UI creation path, so the app's confirmation gates and audit trails stay untouched.
- The creation tool mirrors what any signed-in user can do in the UI: ticket creation is available to the configured identity regardless of role, subject to the same field validation as the application's create form.
- Result caps: default 20 results, maximum 50 — clamped, not an error.
- The existing application remains the system of record; the server adds a conversational read surface only.
- No new persisted artifacts of any kind (no tables, no caches) — pure read path.
