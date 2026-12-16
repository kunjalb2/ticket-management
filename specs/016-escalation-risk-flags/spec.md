# Feature Specification: Escalation Risk Flags

**Feature Branch**: `016-escalation-risk-flags`

**Created**: 2026-12-16

**Status**: Draft

**Input**: User description: "Priority/escalation risk flags: a proactive AI-assisted escalation-risk check for tickets. The system flags tickets at risk of going stale or being under-prioritized — e.g. 'this medium ticket has been open 6 days with an unanswered creator question — consider escalating' — and surfaces these advisory flags on role-scoped dashboards (including the existing Needs Attention queue). Flags are advisory only: no ticket field is ever changed automatically; any suggested priority escalation requires explicit human confirmation with an audit trail (Constitution Principle VII). Reuses the existing AI provider layer with the same degradation philosophy as features 004/013/015."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Leaders see at-risk tickets with reasons on their dashboard (Priority: P1)

A Team Leader opens their dashboard (or the existing Needs Attention queue) and sees, for tickets in their scope, an "escalation risk" section listing tickets at risk of going stale or being under-prioritized. Each entry shows the ticket, a plain-language reason (e.g., "open 6 days at medium priority with an unanswered question from the creator"), and — where applicable — a suggested action (e.g., "consider raising priority to high"). The list is scoped exactly like the rest of the dashboard: Support Team Leaders and Super Admins see all at-risk tickets; other Team Leaders see only tickets within their led teams' visibility. If the evaluation layer is degraded or unavailable, the section simply shows fewer or no flags with a calm "unavailable" state — the rest of the dashboard is unaffected.

**Why this priority**: This is the entire user-facing value — proactive visibility of tickets that need attention before they go stale. Everything else (acting on flags) is supporting machinery.

**Independent Test**: Can be fully tested by seeding tickets that meet known risk conditions (old + low activity, unanswered creator question), signing in as a leader, and verifying the flagged entries appear with reasons in scope — and that out-of-scope tickets do not appear.

**Acceptance Scenarios**:

1. **Given** a ticket in a leader's scope has been open far longer than expected for its priority with no recent activity, **When** the leader views the dashboard, **Then** the ticket appears in the escalation-risk section with a plain-language staleness reason.
2. **Given** a ticket has an unanswered question from its creator, **When** the leader views the dashboard, **Then** the ticket is flagged with a reason naming the unanswered question.
3. **Given** a ticket whose risk conditions would produce a priority recommendation, **When** the leader views the flag, **Then** the suggested target priority and a brief rationale are shown alongside the reason.
4. **Given** a regular Team Leader, **When** they view the escalation-risk section, **Then** only tickets within their existing dashboard visibility appear; out-of-scope at-risk tickets are never shown.
5. **Given** the evaluation layer is degraded (provider unconfigured, unavailable, timed out, or returned unusable output), **When** the leader views the dashboard, **Then** the section degrades to a calm no-flags state — never an error banner — and every other dashboard section renders normally.

---

### User Story 2 - One-click escalation with human confirmation and a full audit trail (Priority: P2)

A leader reviewing an at-risk ticket accepts the flag's suggested priority escalation with one click. The system asks for explicit confirmation before applying anything; on confirmation the ticket's priority is updated through the normal governed path, an immutable history entry is written, and the audit trail records the original recommendation (reason, suggested priority, and which evaluation produced it) beside the human decision. Escalation is never automatic: closing the confirmation dialog changes nothing. Tickets already at the highest priority offer no priority escalation — at most a "pay attention" flag with the reason.

**Why this priority**: Principle VII makes human-confirmed, auditable escalation non-negotiable for any AI-recommended change — but it delivers no standalone value until flags exist (US1), and dismissal (US3) is independent of it.

**Independent Test**: Can be fully tested by viewing a flag with a priority suggestion, confirming the escalation, and verifying the ticket's priority changed and the audit trail shows recommendation + decision side by side; plus verifying a cancelled confirmation leaves the ticket untouched.

**Acceptance Scenarios**:

1. **Given** a flag with a suggested priority escalation, **When** the leader confirms the escalation, **Then** the ticket's priority is updated to the suggested value and the change is recorded in the ticket's history with the acting leader as the actor.
2. **Given** an applied escalation, **When** the audit trail is reviewed, **Then** it shows the original recommendation (including the suggested priority and the risk reason) together with the human decision and final value.
3. **Given** a flag with a suggested priority escalation, **When** the leader cancels the confirmation, **Then** the ticket's priority is unchanged and no history or audit entry is written.
4. **Given** a ticket already at the highest priority, **When** a staleness flag is shown for it, **Then** no priority escalation is suggested or applicable.
5. **Given** a user who is not a leader for the ticket's scope (or a plain Team Member), **When** they attempt to apply an escalation, **Then** the action is denied and the ticket is unchanged.

---

### User Story 3 - Leaders can dismiss flags that do not warrant action (Priority: P2)

A leader who knows a flagged ticket is actually on track (e.g., the customer asked to pause work) can dismiss the flag. The dismissal is recorded, the flag disappears from the section, and it does not re-appear while the same risk condition persists. If the ticket's situation changes such that a *different* risk reason applies, that new reason is evaluated and shown fresh. A dismissed flag leaves a light record so leaders can see what was dismissed (and by whom) if patterns are questioned later.

**Why this priority**: Without dismissal, stale or wrongly-flagged entries erode trust in the section and bury real risks; it is what keeps the flag list actionable. It is independent of escalation (US2) and can ship with or without it.

**Independent Test**: Can be fully tested by dismissing a flag, verifying it disappears and stays gone across reloads while the same condition holds, then changing the ticket's situation so a different reason applies and verifying a fresh flag can appear.

**Acceptance Scenarios**:

1. **Given** an active flag, **When** the leader dismisses it, **Then** the entry disappears from the section and remains absent on reload while the same risk reason still applies.
2. **Given** a dismissed flag whose ticket later meets a different risk reason, **When** the leader views the section, **Then** the new reason is shown as a fresh flag.
3. **Given** a dismissal, **When** reviewed, **Then** the record shows who dismissed it, when, and against which ticket and reason.

---

### User Story 4 - Leaders see a summary of escalation activity (Priority: P3)

On the dashboard, leaders see a compact summary of escalation activity in their scope: how many flags are currently active, how many escalations were applied, how many were dismissed. This gives a quick pulse on whether flagged tickets are actually being handled and whether escalations are justified.

**Why this priority**: Genuine operational value, but it depends on accumulated flag and decision data from US1–US3 and delivers no standalone value on day one.

**Independent Test**: Can be fully tested by seeding active, escalated, and dismissed flags and verifying the leader's summary counts match, scoped to their visibility.

**Acceptance Scenarios**:

1. **Given** flags and decisions exist in a leader's scope, **When** they view the summary, **Then** active/applied/dismissed counts match the underlying records for their scope.
2. **Given** a regular Team Leader, **When** they view the summary, **Then** out-of-scope flags and decisions are excluded from the counts.

---

### Edge Cases

- What happens when the ticket is already at the highest priority? The flag shows the risk reason only; no priority escalation is suggested or applicable.
- What happens when a flagged ticket transitions to a terminal state (done/rejected)? It stops being flagged immediately and disappears from the section.
- What happens when several risk conditions apply to the same ticket at once? The ticket appears once, with the most severe/primary reason shown (and any applicable priority suggestion); not duplicated per reason.
- What happens when the evaluation layer is unconfigured, unavailable, times out, or returns unusable output? The section degrades to a calm no-flags (or reduced-flags) state with a machine-readable, non-user-facing reason; the dashboard's other sections and all ticket operations are unaffected — zero added failures.
- What happens when a ticket's priority was recently changed (e.g., escalated yesterday)? The freshness of the last change feeds the evaluation: a recently-changed ticket is not immediately re-flagged for the same staleness reason.
- What happens when two leaders act on the same flag simultaneously? The governed change path remains the single source of truth — one escalation applies, the other receives a normal conflict outcome; the audit trail stays consistent.
- What happens when the creator question later gets answered? The unanswered-question risk reason no longer applies and the flag clears (or is superseded) without anyone dismissing it.
- What happens when a leader's team membership changes? Flags and decisions follow the existing role-scoped visibility rules at view time; no per-user cached lists exist.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST evaluate actionable tickets (open / in-progress / on-hold) in a leader's scope for escalation risk, using at least: (a) age-in-current-state relative to the ticket's priority, and (b) an unanswered question from the ticket's creator.
- **FR-002**: The system MUST surface active escalation-risk flags, each with the ticket reference, a plain-language reason, and where applicable a suggested target priority with a brief rationale, on the role-scoped dashboard and within the existing Needs Attention queue.
- **FR-003**: Flag visibility MUST follow the existing role-scoped ticket visibility rules: Support Team Leaders and Super Admins see all flags; other Team Leaders see flags for tickets in their scope; Team Members MUST NOT see flags for other users' tickets.
- **FR-004**: A flag MUST be advisory only: the system MUST NOT change any ticket field automatically as a result of evaluating or displaying a flag.
- **FR-005**: Applying a suggested escalation MUST require explicit human confirmation; cancelling the confirmation MUST leave the ticket and all records untouched.
- **FR-006**: An applied escalation MUST update the ticket's priority through the governed change path and MUST write an immutable history entry with the acting human as the actor.
- **FR-007**: Every applied escalation MUST be recorded in an immutable audit trail containing: the original recommendation (risk reason, suggested priority, and which evaluation produced it), the human decision, the acting user, and the final applied value. The recommendation MUST NOT be retroactively alterable.
- **FR-008**: Only Team Leaders and Super Admins (per ticket scope) MAY apply escalations or dismiss flags; other roles MUST be denied indistinguishably from other forbidden actions.
- **FR-009**: A leader MUST be able to dismiss a flag; a dismissed flag MUST NOT re-appear while the same risk reason persists, and MUST re-evaluate fresh if a different risk reason applies.
- **FR-010**: Dismissals MUST be recorded (ticket, reason dismissed against, dismissing user, time) and MUST NOT alter the ticket itself.
- **FR-011**: Every evaluation-failure condition (provider unconfigured, disabled, unavailable, timeout, unusable output) MUST degrade to a calm typed outcome on the flags surface; the system MUST NEVER surface these as user-facing errors, and the flags evaluation MUST NOT add any failure mode to the dashboard, ticket list, or ticket operations.
- **FR-012**: The risk evaluation MUST reuse the existing configurable AI provider layer and follow the same degradation philosophy as the existing AI features; deterministic rule-based signals (age, unanswered question) MUST remain computable and displayable without any AI call.
- **FR-013**: Risk evaluation MUST reflect current data at view time: terminal-status tickets are never flagged; a ticket whose blocking condition resolves (e.g., question answered) clears its flag without manual dismissal.
- **FR-014**: The system MUST NOT send any user-identifying data beyond the ticket's own content (description, status, priority, timestamps, question state) to the AI provider, and MUST NOT log AI provider credentials anywhere.
- **FR-015**: Leaders MUST see a scoped summary of escalation activity (active flags, applied escalations, dismissed flags) on the dashboard.

### Key Entities *(include if data involved)*

- **Escalation Risk Flag**: An advisory flag tying one ticket to one risk reason at a point in view time. Attributes: the ticket, the risk reason (staleness / unanswered creator question, with plain-language detail), an optional suggested target priority with rationale, and lifecycle state (active / dismissed / superseded). A ticket has at most one active flag; the primary (most severe) reason wins.
- **Escalation Decision Record**: The immutable audit record for an applied escalation: the original recommendation (reason, suggested priority, evaluation provenance), the human decision, the acting user, and the final applied priority. Linked to exactly one ticket and one flag; immutable once written.
- **Dismissal Record**: Who dismissed which flag against which ticket and reason, and when. Immutable; never modifies the ticket.
- **Evaluation Result**: The typed outcome of one evaluation pass over a leader's scope — flagged entries or a typed no-result outcome with a machine-readable degradation reason. Not persisted.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A leader viewing the dashboard sees current, correctly scoped at-risk tickets for their scope within the normal dashboard load time — flag evaluation adds no more than a few seconds under normal conditions, and exceeding any bounded wait degrades to the calm no-flags state rather than delaying the dashboard.
- **SC-002**: Applying an escalation takes exactly one confirmation action, and 100% of applied escalations have a complete immutable audit trail (original recommendation + human decision + final value).
- **SC-003**: Zero ticket operations fail or change behavior due to the flags feature under any evaluation-layer condition — the flags layer is failure-invisible to everything else.
- **SC-004**: Over successive use, the share of flagged tickets that receive a leader action (escalate or dismiss) is measurable from the records, giving a concrete signal on flag precision; dismissed-vs-escalated ratio is visible per leader scope.
- **SC-005**: The feature is invisible to users who don't use it: Team Members' dashboards, ticket lists, and ticket flows are byte-identical to today's behavior — no new required steps, no new noise.

## Assumptions

- **Advisory-only is constitutional, not optional**: Constitution Principle VII mandates that no AI recommendation is auto-applied; the confirmation gate and audit trail (FR-005–FR-007) are therefore functional requirements, not design choices.
- **v1 evaluates on view** (when a leader loads the dashboard / requests the flags surface): no scheduler or background job is introduced; this matches the "background or on-view check" intent with the simplest mechanism, and evaluation state is derived from current ticket data (FR-013), not cached per user.
- **Flag audience for v1 is Team Leaders and Super Admins** (matching the existing Needs Attention queue audience); per-assignee flag surfacing (e.g., on the member's own board) is out of scope for v1.
- **Staleness thresholds** (what counts as "too long" per priority) use documented, proportional defaults (higher priority ⇒ shorter tolerance); fine-tuning thresholds per team is out of scope for v1.
- **Escalation changes only priority** — not assignee, status, or category — in v1; it reuses the existing governed mutation path for ticket updates with a new, typed history entry kind.
- **Dismissal records and escalation decision records are separate append-only records**; neither edits the ticket beyond the confirmed priority change.
- Content is English text; no multilingual handling is claimed.
- No changes to the existing AI ticket assignment, assistant, or triage-suggestion features.
