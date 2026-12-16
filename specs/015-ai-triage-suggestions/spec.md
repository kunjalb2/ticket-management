# Feature Specification: AI Triage Suggestions on Ticket Creation

**Feature Branch**: `015-ai-triage-suggestions`

**Created**: 2026-12-15

**Status**: Draft

**Input**: User description: "AI triage suggestions on ticket creation: When a user composes a new ticket, the system can call an AI provider to suggest a category (matched only against existing active categories), an optional priority, and a short tightened summary with brief reasoning. Suggestions are presented as a dismissible suggestion strip with an Apply action that only pre-fills the form fields — suggest-only, never automatic writes."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Suggest-only triage pre-fill on the ticket creation form (Priority: P1)

A Team Member is creating a ticket and has written a title and description but is unsure which category fits or how urgent it is. They request an AI suggestion; the system shows a suggestion strip with a proposed category, optional priority, a short tightened summary of the issue, and a brief reason for the proposal. The user clicks **Apply** to pre-fill the category (and priority) fields, then reviews, edits, and submits the ticket exactly as they would have without the feature. If the suggestion looks wrong, they dismiss it and choose values themselves.

The system never submits, saves, or mutates anything on the user's behalf: the only effect of Apply is populating form fields the user still fully controls before the normal ticket creation flow runs.

**Why this priority**: This is the entire user-facing value of the feature — better-categorized, better-described tickets at creation time. Everything else in the feature is supporting infrastructure.

**Independent Test**: Can be fully tested by opening the ticket creation form, entering a title/description, requesting a suggestion, and verifying Apply pre-fills (but does not submit) the fields while Dismiss leaves the form untouched — delivers correct categorization input without any automatic action.

**Acceptance Scenarios**:

1. **Given** a signed-in user with a completed title and description, **When** they request a triage suggestion, **Then** a suggestion strip appears showing a proposed category drawn from the existing active category list, an optional proposed priority, a one-line summary, and a brief rationale.
2. **Given** a suggestion strip is displayed, **When** the user clicks Apply, **Then** the category and priority fields are populated with the suggested values and the user can still edit every field before submitting.
3. **Given** a suggestion strip is displayed, **When** the user dismisses it, **Then** the form is unchanged, no fields are populated, and no further suggestions appear until the user requests one again.
4. **Given** the user has applied a suggestion, **When** they change the category and submit the ticket, **Then** the ticket is created with the user's final values, not the AI's original suggestion.
5. **Given** a user who never requests a suggestion, **When** they create a ticket, **Then** the flow is identical to today's behavior with no new required steps.

---

### User Story 2 - Graceful degradation when the AI layer cannot suggest (Priority: P2)

Any condition that prevents a good suggestion — AI provider not configured, provider unavailable or slow, an unparseable response, or a suggested category that doesn't match any real active category — results in **no suggestion**, never an error. The user sees the suggestion strip simply not appear (or an unobtrusive "no suggestion available" state), and ticket creation continues exactly as it does today.

**Why this priority**: The feature must never become a new failure mode for the most critical flow in the system (creating tickets). This story guarantees the baseline is untouched regardless of AI health.

**Independent Test**: Can be fully tested by exercising the suggestion request under each failure condition (unconfigured provider, timeout, malformed response, unmatched category) and verifying each yields a calm no-suggestion outcome — delivers confidence that the AI layer can never break ticket creation.

**Acceptance Scenarios**:

1. **Given** no AI provider is configured or enabled, **When** the user requests a suggestion, **Then** the system returns a typed "no suggestion" outcome (with a machine-readable reason such as misconfigured/unavailable) and the form shows no error.
2. **Given** the AI provider fails, returns malformed output, or exceeds the bounded wait time, **When** the user has requested a suggestion, **Then** the outcome is the same calm no-suggestion state, and the ticket creation flow is unaffected.
3. **Given** the AI proposes a category name that does not match any currently active category, **When** the suggestion is processed, **Then** the category part of the suggestion is dropped (the strip offers only what matched) rather than presenting an invented category.
4. **Given** the user's title/description is too short or empty to suggest from, **When** a suggestion is requested, **Then** the system declines to ask the AI and returns a no-suggestion outcome without wasting the attempt.

---

### User Story 3 - Auditable suggestions and human overrides (Priority: P2)

Every AI triage suggestion is recorded together with its outcome: what was suggested (category, priority, summary), whether the user applied it, and what the user ultimately submitted (including any override of a suggested value), linked to the resulting ticket. Because AI recommendations are advisory by project law (Constitution Principle VII), the system must never auto-apply a suggestion, and every override must be traceable alongside the original recommendation.

**Why this priority**: Principle VII makes auditability non-negotiable for any AI recommendation, so this is a constitutional requirement rather than an enhancement — but it delivers no standalone user value until User Story 4 consumes it, hence shared P2.

**Independent Test**: Can be fully tested by requesting a suggestion, applying it (or overriding it), creating the ticket, and verifying the recorded suggestion-outcome trail shows the original recommendation, the applied/overridden decision, and the final ticket values.

**Acceptance Scenarios**:

1. **Given** a user applied a suggestion and submitted the ticket, **When** the ticket is created, **Then** the audit trail for that ticket records the original suggestion, that it was applied, and the final submitted values.
2. **Given** a user applied a suggestion but changed the category before submitting, **When** the ticket is created, **Then** the audit trail records both the AI's original recommendation and the user's override, linked to the ticket.
3. **Given** a user dismissed or never used a suggestion, **When** the ticket is created, **Then** no suggestion-outcome audit row is created for that ticket (a dismissed strip leaves no trace on the record).
4. **Given** any recorded suggestion outcome, **When** reviewed, **Then** the AI's recommendation cannot be retroactively altered and the human decision is always present beside it.

---

### User Story 4 - Leaders see triage suggestion accuracy (Priority: P3)

A Team Leader or Super Admin can see how the triage suggestions are performing for their team: for tickets in their scope, how often suggestions were applied vs. overridden vs. unused, and — most usefully — which suggested categories users most frequently override to a different category. This is a read-only insight built entirely on the User Story 3 audit trail.

**Why this priority**: Genuine operational value (it reveals taxonomy gaps and suggestion quality), but it depends on accumulated audit data from Story 3 and delivers no value on day one.

**Independent Test**: Can be fully tested by creating tickets with recorded suggestions (some applied, some overridden) and verifying a leader can view per-ticket suggestion outcomes and aggregate applied/overridden counts — delivers visibility into whether AI triage is helping.

**Acceptance Scenarios**:

1. **Given** tickets with recorded suggestion outcomes exist in a leader's scope, **When** the leader views the triage insights, **Then** they see counts of applied, overridden, and unused suggestions for those tickets.
2. **Given** a leader reviews the insights, **When** a category is repeatedly overridden to the same different category, **Then** that pattern is visible in the breakdown.
3. **Given** a Team Member (non-leader), **When** they attempt to view the triage insights, **Then** they cannot see other users' suggestion data (access follows the existing role-scoped visibility rules).

---

### Edge Cases

- What happens when the active category list changes (a category is deactivated or renamed) between requesting a suggestion and applying it? Apply must still only ever populate field values; on submit the ticket creation validation remains the single source of truth for category validity.
- What happens when the user requests suggestions repeatedly in quick succession? Rapid repeat requests must not pile up: only the latest requested suggestion is shown, and earlier pending ones are ignored when they arrive.
- What happens when the user applies a suggestion and then clears the description and rewrites it? The strip reflects the values as applied; the user may re-request a fresh suggestion, but the system never silently re-suggests over an applied value.
- How does the system handle a suggestion arriving after the user has already submitted the ticket? It is discarded; nothing is written anywhere.
- What happens when the AI proposes a priority value outside the system's known priority scale? The priority part of the suggestion is dropped; the category/summary parts still apply.
- How does the system handle tickets created with a suggestion while the audit write fails? Suggestion recording must never block or fail ticket creation — a failed audit write degrades to an unrecorded suggestion, with the failure logged server-side.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Any signed-in user who can create tickets MUST be able to request an AI triage suggestion from the ticket creation form, providing the ticket title and description as input. Suggestions are requested ONLY by explicit user action (e.g., a "Suggest fields" button); the system MUST NOT auto-request suggestions as the user types, and MUST NOT request more than once per explicit request.
- **FR-002**: A suggestion MUST consist of, at most: a proposed category, an optional proposed priority, a one-line summary of the issue, and a brief rationale — each part independently optional in the response.
- **FR-003**: The proposed category MUST be matched case- and whitespace-insensitively against the currently **active** categories only; a proposed category that matches no active category MUST be dropped, and the system MUST NOT present invented category names.
- **FR-004**: The Apply action MUST only pre-fill the creation form's fields; the system MUST NOT submit, persist, or mutate any ticket server-side as part of suggesting or applying (suggest-only).
- **FR-005**: The user MUST retain the ability to edit or clear any pre-filled field before submitting; a suggestion MUST NOT lock or restrict any form field.
- **FR-006**: The suggestion strip MUST be dismissible; a dismissed suggestion MUST leave the form unchanged and MUST NOT produce a suggestion-outcome audit record.
- **FR-007**: Every failure condition (provider unconfigured, disabled, unavailable, timeout, malformed response, unmatched category, insufficient input) MUST degrade to a typed no-suggestion outcome carrying a machine-readable reason; the system MUST NEVER surface these as user-facing errors on the creation form.
- **FR-008**: The suggestion request MUST complete within a bounded wait time; when the bound is exceeded the outcome is the typed no-suggestion state.
- **FR-009**: When a suggestion leads to a created ticket (applied or applied-then-overridden), the system MUST record an immutable suggestion-outcome audit record linked to the ticket, containing: the original recommendation (category, priority, summary), whether it was applied, and the final submitted values.
- **FR-010**: Suggestion-outcome audit records MUST be viewable by Team Leaders and Super Admins for tickets in their scope (respecting existing role-scoped visibility), and MUST NOT be visible to other Team Members.
- **FR-011**: Recording a suggestion outcome MUST never block, delay, or fail ticket creation.
- **FR-012**: The suggestion mechanism MUST reuse the existing configurable AI provider layer (provider selected by the existing environment-driven provider setting) and MUST follow the same degradation philosophy as the existing AI assignment feature.
- **FR-013**: Only the most recently requested suggestion MUST be shown; superseded responses MUST be discarded, and a response arriving after the user has submitted the ticket MUST be discarded entirely.
- **FR-014**: The system MUST NOT send any user-identifying data beyond the ticket title and description text to the AI provider, and MUST NOT log AI provider credentials anywhere.

### Key Entities *(include if feature involves data)*

- **Triage Suggestion Outcome**: A record tying one AI recommendation to one created ticket. Attributes: the suggested category, suggested priority, suggested summary, whether the user applied the suggestion, and the final submitted category/priority. Linked to exactly one ticket; immutable once written.
- **Suggestion Request Result**: The typed outcome of one suggestion request — either a suggestion (with its parts) or a no-suggestion outcome with a machine-readable reason (e.g., misconfigured, unavailable, timeout, no matching category, insufficient input). Not persisted unless it leads to a created ticket (then see Triage Suggestion Outcome).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A requested suggestion appears on the creation form within 5 seconds under normal conditions; requests exceeding the bounded wait degrade to the no-suggestion state rather than hanging the form.
- **SC-002**: Applying a suggestion takes exactly one user action, and the user can review and change any pre-filled field before submitting — no automatic submission is possible at any point.
- **SC-003**: 100% of suggestion-led ticket creations have a complete, immutable suggestion-outcome trail (original recommendation + human outcome) auditable by authorized roles.
- **SC-004**: Ticket creation succeeds at the same rate whether or not the AI layer is healthy — zero added failures from the suggestion mechanism across all degradation conditions.
- **SC-005**: Over successive use, the share of tickets whose final category differs from the suggested category (override rate) is measurable per category from the audit trail, giving leaders a concrete signal for taxonomy gaps.
- **SC-006**: The feature is invisible to users who don't use it: the creation flow for a user who never requests a suggestion requires no additional steps and shows no suggestion UI beyond the optional affordance to request one.

## Assumptions

- **Audit logging is required, not optional**: the original description left this as a decision to settle, but Constitution Principle VII ("AI-Assisted Decisions Require Human Override") mandates that every AI recommendation and every override be recorded and traceable. This spec therefore treats suggestion-outcome recording as a functional requirement (FR-009), not a choice.
- Suggestions are requested only on demand by explicit user action (settled during specification: explicit button only — no auto-suggest while typing, for predictable AI cost and no surprise UI).
- Suggestions are synchronous within the bounded wait; no background job is introduced for the suggestion itself.
- The suggestion feature applies only to the dedicated ticket creation flow; editing an existing ticket to re-suggest triage is out of scope for v1.
- Content is English text; no multilingual handling is claimed.
- No changes are made to the existing AI ticket assignment feature; better-categorized tickets simply improve its inputs.
- Per-ticket visibility of the audit trail follows the existing role-scoped ticket visibility rules (leaders see their teams' tickets, Super Admins see all).
