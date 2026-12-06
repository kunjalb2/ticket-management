# Feature Specification: AI-Based Ticket Assignment

**Feature Branch**: `004-ai-ticket-assignment`

**Created**: 2026-10-31

**Status**: Draft

**Input**: User description: "Build AI-Based Ticket Assignment for the Ticket Management System (depends on 003-ticket-core-lifecycle). When a ticket reaches the assignment stage, call the OpenAI API with: ticket category, ticket description, and the skill/bio profiles of all active Support Team members. AI returns a ranked recommendation (top candidate + confidence/reasoning) for the best-matched Support member. System auto-assigns the top recommendation, subject to configurable rules (e.g., respect existing workload caps if defined later). Super Admin or Support Team Leader can override the AI recommendation and manually reassign; both the original AI recommendation and the override MUST be stored in ticket history for traceability (per constitution principle on AI overrides). If the OpenAI API call fails or times out, the system MUST fall back gracefully to the manual assignment flow from 003 rather than blocking ticket creation. Success criteria: creating a ticket with a description matching one Support member's skill profile results in that member being auto-assigned, with the AI's reasoning visible to the Team Leader/Admin; simulating an API failure still allows the ticket to reach assignment stage via manual fallback."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Ticket is auto-assigned to the best-matched Support member (Priority: P1)

When a ticket reaches the assignment stage — it is OPEN and has no assignee
(either created directly in a no-approval category, or just approved from
PENDING_APPROVAL) — the system consults an external AI recommendation
service. It sends the ticket's category, the ticket's description, and the
skill/bio profiles of every currently active Support Team member. The
service responds with a ranked recommendation: a top candidate, a
confidence level, and a human-readable reasoning explaining the match. The
system assigns the ticket to the recommended member and records the full
recommendation — recommended member, confidence, reasoning, and the inputs
the recommendation was based on — in the ticket's history.

**Why this priority**: This is the feature's core value — tickets land on
the right person without anyone triaging them by hand, which removes the
manual assignment bottleneck this feature exists to eliminate.

**Independent Test**: Can be fully tested by activating two Support Team
members with distinct skill profiles, creating a ticket whose description
clearly matches one member's profile, and verifying that member becomes the
assignee without any human assignment action, and that the recommendation
details appear in the ticket's history.

**Acceptance Scenarios**:

1. **Given** two active Support Team members with distinct skill profiles,
   **When** a ticket is created whose category and description match one
   member's profile, **Then** that member becomes the ticket's assignee
   without any manual assignment action.
2. **Given** a ticket that just moved from PENDING_APPROVAL to OPEN,
   **When** it reaches the assignment stage, **Then** the AI-based
   assignment flow runs exactly as it does for directly created OPEN
   tickets.
3. **Given** a ticket at the assignment stage, **When** the AI service
   returns a recommendation, **Then** the ticket's history records the
   recommended member, the confidence level, the reasoning, and that the
   assignment was made by the AI flow (as distinct from a human actor).
4. **Given** a ticket at the assignment stage, **When** the AI service
   responds, **Then** the recommendation names only a currently active
   Support Team member; a response naming anyone else is treated as
   unusable (see User Story 2).
5. **Given** the assignment stage, **When** the AI flow runs, **Then** the
   ticket is assigned within a bounded wait time (see SC-005) rather than
   stalling indefinitely.

---

### User Story 2 - Assignment survives AI service failure via manual fallback (Priority: P1)

If the AI recommendation service is unreachable, errors, times out, or
returns a response the system cannot use (for example, it names someone who
is not an active Support Team member), the system does not block the
ticket. The ticket simply remains in the manual assignment flow defined by
003: it stays OPEN and unassigned, a Super Admin or the Support Team Leader
can assign it exactly as before, and the ticket's history records that the
AI attempt failed and fell back to manual assignment. The ticket creator
experiences no error and no lost ticket.

**Why this priority**: An external AI dependency must never make ticket
creation or progression fail — assignment availability is a guarantee of
the 003 lifecycle, and this story preserves it when the AI service is down.

**Independent Test**: Can be fully tested by making the AI service
unavailable (or simulating a timeout), creating a ticket, and verifying the
ticket still reaches OPEN, remains assignable through the manual flow, and
its history records the fallback.

**Acceptance Scenarios**:

1. **Given** the AI recommendation service is unavailable, **When** a
   ticket is created in a no-approval category, **Then** the ticket is
   still created with status OPEN, the creator receives no error about
   assignment, and the ticket can be assigned manually as in 003.
2. **Given** the AI service times out before responding, **When** the
   bounded wait time elapses, **Then** the system gives up on the AI
   attempt, the ticket remains OPEN and unassigned, and the history records
   the failed attempt and the fallback to manual assignment.
3. **Given** the AI service responds with a result the system cannot use
   (unparseable, or naming a non-active/non-Support user), **When** the
   response is processed, **Then** the ticket remains OPEN and unassigned,
   remains manually assignable, and the history records the fallback.
4. **Given** a ticket whose AI assignment failed earlier, **When** a Super
   Admin later assigns it manually, **Then** the manual assignment is
   recorded in history exactly as in 003.

---

### User Story 3 - Humans can override the AI's choice, fully traceably (Priority: P2)

At any time after an AI-based assignment — and equally for tickets assigned
manually or still unassigned — a Super Admin or the Support Team Leader can
reassign the ticket to a different Support Team member, exactly as in 003.
When the ticket has an AI recommendation on record, the reassignment is
treated as an override of that recommendation: the ticket's history keeps
the original AI recommendation intact and appends the override entry
showing who reassigned, when, from whom, and to whom. Nothing in the
history can be edited or deleted (same immutability rules as 003).

**Why this priority**: The AI will not always be right, and the
constitution requires a human override path with a complete audit trail;
the feature is trustworthy only if this exists — but it builds directly on
the auto-assignment story.

**Independent Test**: Can be fully tested by letting the AI assign a
ticket, reassigning it as a Support Team Leader to a different member, and
verifying the history shows both the original AI recommendation and the
override with actor, timestamp, and reassignment details.

**Acceptance Scenarios**:

1. **Given** a ticket auto-assigned by the AI flow, **When** the Support
   Team Leader reassigns it to a different Support Team member, **Then**
   the assignee changes, the history keeps the original AI recommendation
   entry unchanged, and a new override entry records the actor, timestamp,
   previous assignee, and new assignee.
2. **Given** a ticket auto-assigned by the AI flow, **When** a Super Admin
   reassigns it, **Then** the override is recorded the same way.
3. **Given** a ticket with an AI recommendation on record, **When** any
   user attempts to edit or delete the recommendation or override history
   entries, **Then** no such action exists; both entries remain unchanged
   (immutability as in 003).
4. **Given** a ticket assigned manually (no AI recommendation on record),
   **When** a Super Admin or Team Leader reassigns it, **Then** the flow
   and history behave exactly as in 003.

---

### User Story 4 - Team Leader and Super Admin see why the AI chose (Priority: P3)

A Super Admin or the Support Team Leader viewing a ticket assigned by the
AI flow can see the AI's recommendation details: the recommended member,
the confidence level, the reasoning in plain language, and the fact that
the assignment came from the AI flow. This visibility is what makes the
override decision (User Story 3) an informed one. Plain Team Members and
Support Team members see the ticket's assignee and history as in 003, but
the AI's internal recommendation details are reserved for the override-
capable roles.

**Why this priority**: Valuable for trust and oversight, but nothing
blocks the core assignment value without it — the reasoning is captured in
history by User Story 1 regardless.

**Independent Test**: Can be fully tested by opening an AI-assigned ticket
as a Team Leader and as a plain Team Member and verifying the former sees
the recommendation details and the latter does not.

**Acceptance Scenarios**:

1. **Given** an AI-assigned ticket, **When** the Support Team Leader views
   it, **Then** they can see the recommended member, confidence, and
   reasoning.
2. **Given** an AI-assigned ticket, **When** a Super Admin views it,
   **Then** they can see the same recommendation details.
3. **Given** an AI-assigned ticket, **When** a plain Team Member or the
   assigned Support member views it, **Then** they see the assignee and
   standard history but not the AI recommendation's internal details
   (confidence/reasoning).
4. **Given** a ticket whose AI attempt fell back to manual, **When** the
   Support Team Leader views it, **Then** they can see the fallback record
   in the history.

---

### Edge Cases

- What happens when there are no active Support Team members at the
  assignment stage? The AI flow is skipped (there is no one to recommend);
  the ticket stays OPEN and unassigned in the manual flow, and history
  records the skipped attempt.
- What happens when every active Support member's profile is empty (no
  skills/bio)? The recommendation request still proceeds with what is
  available; the AI may produce a low-quality recommendation, which the
  override path (User Story 3) exists to correct.
- What happens when the AI recommends a member who is deactivated or moved
  off the Support Team between recommendation and assignment? The system
  treats the recommendation as unusable and falls back to manual
  assignment (User Story 2).
- What happens when the ticket is rejected or otherwise leaves the workable
  states while the AI request is in flight? The AI result is discarded; the
  ticket is never assigned while in a non-workable state.
- What happens when a human assigns the ticket manually at the same moment
  the AI flow is assigning? Exactly one assignment wins; the other actor
  gets a clear conflict message, and history contains exactly one
  assignment event for that moment (same concurrency rule as 003).
- What happens when the AI returns a ranked list whose lower-ranked
  entries conflict with future configurable rules? Only the top candidate
  is acted on in this specification; ranked-below candidates are stored
  with the recommendation for future rule use but never auto-assigned.
- What happens when the configurable rule set disqualifies the top
  candidate (e.g., a future workload cap)? Assignment falls back to the
  manual flow with history recording that a rule filtered out the
  recommendation.

## Requirements *(mandatory)*

### Functional Requirements

**AI recommendation request**

- **FR-001**: When a ticket reaches the assignment stage (OPEN with no
  assignee), the system MUST request a recommendation from the external AI
  service, providing the ticket's category, the ticket's description, and
  the skill/bio profiles of all currently active Support Team members.
- **FR-002**: The system MUST request the recommendation in a form the AI
  service can return in a predictable, machine-readable structure
  containing at minimum: the top candidate (an identifiable Support Team
  member), a confidence level, human-readable reasoning, and the ranked
  remaining candidates.
- **FR-003**: The system MUST wait for the AI response no longer than a
  bounded time; on timeout it MUST abandon the AI attempt and fall back to
  manual assignment.
- **FR-004**: The system MUST validate every AI response before acting on
  it: the response must be interpretable and its top candidate must be a
  currently active Support Team member; any invalid response MUST be
  treated as a failed attempt.

**Auto-assignment**

- **FR-005**: The system MUST assign the ticket to the AI's top candidate
  automatically, with no human action required, subject only to
  configurable assignment rules.
  **Recorded exception to Constitution Principle VII** (per decision of
  2026-10-31, allowed by constitution Governance): the AI recommendation
  is applied automatically rather than requiring a confirmation step
  first. The human-in-the-loop obligation is satisfied by the
  always-available override path (FR-009, FR-010) combined with full
  traceability of every recommendation and override (FR-007, FR-011):
  any human with override authority can correct the AI's choice at any
  time, and every AI decision and human override is permanently visible
  in ticket history.
- **FR-006**: Auto-assignment MUST respect the configurable assignment
  rules in force at the time (none are defined in this specification; a
  rule that disqualifies the top candidate MUST result in manual fallback,
  not a rule-violating assignment).
- **FR-007**: The system MUST record in the ticket's history, at minimum:
  that the assignment came from the AI flow, the recommended member, the
  confidence level, the plain-language reasoning, the ranked remaining
  candidates, and a description of the inputs the recommendation was based
  on (ticket category/description summary and the profiles provided).
- **FR-008**: The system MUST NOT auto-assign a ticket in any state other
  than the assignment stage (OPEN and unassigned); a ticket that leaves a
  workable state while the AI attempt is in flight MUST NOT be assigned by
  the AI flow.

**Override and traceability**

- **FR-009**: A Super Admin or the Support Team Leader MUST be able to
  reassign an AI-assigned ticket to any active Support Team member at any
  time, using the same reassignment capability as 003.
- **FR-010**: When a reassignment overrides a ticket that has an AI
  recommendation on record, the system MUST keep the original AI
  recommendation history entry unchanged and MUST record the override as a
  new entry containing the overriding actor, timestamp, previous assignee,
  and new assignee.
- **FR-011**: Ticket history entries recording AI recommendations,
  fallbacks, and overrides MUST be immutable for all roles, including
  Super Admin (same rule as 003).
- **FR-012**: The manual assignment and reassignment flow from 003 MUST
  remain fully available at all times, for all tickets, regardless of
  whether the AI flow succeeded.

**Fallback and resilience**

- **FR-013**: If the AI request fails for any reason — service
  unavailable, error response, timeout, or an invalid/unusable response
  (FR-004) — the system MUST fall back to the manual assignment flow from
  003 and MUST NOT block ticket creation, ticket progression, or manual
  assignment.
- **FR-014**: Every failed or skipped AI attempt MUST be recorded in the
  ticket's history with the reason (unavailable, timeout, invalid
  response, no active members, rule-disqualified).
- **FR-015**: A ticket creator whose ticket's AI assignment failed MUST
  experience normal ticket creation (no error surfaced to the creator due
  to the AI failure).

**Visibility and permissions**

- **FR-016**: The AI recommendation details (recommended member,
  confidence, reasoning, ranked candidates) and fallback records MUST be
  visible to the Super Admin and the Support Team Leader.
- **FR-017**: The AI recommendation's internal details (confidence,
  reasoning, ranked candidates) MUST NOT be exposed to plain Team Members
  or Support Team members; they see the assignee and standard history as
  in 003.
- **FR-018**: Only currently active Support Team members MAY be assigned
  by the AI flow or named as valid override targets (same constraint as
  003).

### Key Entities *(include if feature involves data)*

- **AI Recommendation** (record kept within ticket history): the external
  AI service's answer for one ticket — recommended member, confidence
  level, plain-language reasoning, ranked remaining candidates, the inputs
  the recommendation was based on (category, description summary, member
  profiles provided), and which AI service/model version produced it, so
  any decision is traceable end to end (constitution Principle VII).
- **Assignment Fallback record** (within ticket history): the record that
  an AI attempt failed or was skipped, with the reason and timestamp.
- **Override record** (within ticket history): a reassignment of an
  AI-assigned ticket, capturing the overriding actor, timestamp, previous
  assignee, and new assignee — appended after, and never replacing, the
  original AI recommendation entry.
- **Assignment rules** (configurable settings, none defined in this
  specification): the future hook (e.g., workload caps) that auto-
  assignment must respect; a rule that disqualifies a candidate causes
  manual fallback.
- **Ticket / Support member profile**: existing entities from 003 and 001
  — tickets (category, description, priority, status, assignee, history)
  and Support Team members (active flag, skills, bio). This feature reads
  them and extends ticket history; it does not change their definitions.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Creating a ticket whose category and description match one
  active Support member's skill profile results in that member being the
  ticket's assignee, with no manual assignment action taken.
- **SC-002**: For every AI-assigned ticket, the Super Admin and Support
  Team Leader can see the AI's reasoning, the recommended member, and the
  confidence level.
- **SC-003**: With the AI service simulated as failing (unreachable,
  erroring, or timing out), tickets still reach the assignment stage and
  can be completed via manual assignment — 100% of tickets remain
  assignable in this situation.
- **SC-004**: 100% of reassignments of AI-assigned tickets appear in
  ticket history alongside the untouched original AI recommendation.
- **SC-005**: AI-based assignment completes within 10 seconds of the
  ticket entering the assignment stage in the happy path; on failure, the
  fallback state (OPEN, unassigned, manually assignable) is reached within
  15 seconds.
- **SC-006**: In a period where the AI service is fully down, zero tickets
  are lost, zero creations error out because of assignment, and every
  affected ticket's history shows the fallback record.

## Assumptions

- The external AI service is the OpenAI API, per the feature description;
  the requirements deliberately say "AI service" so the specification
  stays technology-agnostic.
- The AI service is asked for a structured response (one identifiable top
  candidate plus ranked alternates, confidence, and reasoning) so the
  system can validate and act on it reliably.
- No confidence threshold gates auto-assignment in this version: any valid
  recommendation (FR-004) is acted on. A minimum-confidence rule can be
  added later as one of the configurable assignment rules (FR-006).
- A default bounded wait time of 10 seconds applies to the AI request
  (SC-005); the exact value may be tuned during planning.
- Workload caps and other assignment rules are out of scope for this
  specification — only the requirement that auto-assignment must respect
  such rules when they exist (FR-006).
- "Skill/bio profiles" means the skills and bio already maintained for
  users by 001-user-team-management; this feature adds no new profile
  editing.
- Approval flow, statuses, and manual assignment rules are unchanged from
  003; this feature only inserts the AI step at the assignment stage and
  extends ticket history with new entry types.
- Auto-assignment applies the AI's top candidate without a prior
  confirmation step. This is a recorded exception to Constitution
  Principle VII (see FR-005); the constitution's override and audit
  requirements are fully honored (FR-009–FR-011, User Story 3).
