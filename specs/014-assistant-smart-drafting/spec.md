# Feature Specification: Assistant Smart Drafting & UI Polish

**Feature Branch**: `014-assistant-smart-drafting`

**Created**: 2026-12-10

**Status**: Draft

**Input**: User description: "We need to improve the UI of the assistant page and we found one issue as well in chat functionality. When asked to raise a ticket ('raise a new ticket as I am unable to login to client crm even if connected to VPN'), the assistant asked back for category and priority. The assistant should be smart enough to identify the category itself (not ask), default priority for such a case is critical, and it should extract category, description etc. and then ask for confirmation only. This is just one example — the assistant must be smart enough that one valid prompt is enough, with minimal manual interaction, for all tools available."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - One-prompt ticket drafting (Priority: P1)

A signed-in user asks the assistant to raise a ticket in a single natural sentence — "raise a new ticket as I am unable to login to client CRM even if connected to VPN". Instead of interrogating the user for fields the message already implies, the assistant derives a complete ticket draft in one turn: a concise title, a description that preserves the user's own words and adds the inferred context, the best-matching existing ticket category, and an inferred priority — for this example, "unable to login / blocked from working" maps to **critical**. The assistant then shows the full draft as a confirmation summary and creates the ticket only after the user confirms. The user never has to answer "what category?" or "what priority?" for a request that carries enough signal on its own.

**Why this priority**: This is the exact failure the feature was filed against and the highest-friction moment in the current assistant: the very first mutation flow a user tries stalls into a question-and-answer loop. Fixing it delivers the core promise — "one valid prompt is enough" — for the most valuable write path.

**Independent Test**: Can be fully tested by sending a single complete ticket request and verifying the assistant replies with a ready-to-confirm draft (not follow-up questions) whose category and priority match what the message implies; then confirming and verifying the ticket is created with exactly those values.

**Acceptance Scenarios**:

1. **Given** a signed-in user, **When** they send "raise a new ticket as I am unable to login to client crm even if connected to VPN", **Then** the assistant responds in a single turn with a complete draft — title, description derived from the message, an existing category matching a login/access/IT-support-type category, and priority **critical** — presented for confirmation, with **no** follow-up question about category or priority.
2. **Given** a signed-in user whose request names an incident with mild urgency ("my printer is offline again, please raise a ticket"), **When** the assistant drafts the ticket, **Then** the inferred priority reflects the message's urgency (low or medium, not critical), demonstrating inference rather than blanket defaulting.
3. **Given** a signed-in user whose message fully specifies the request ("raise a high-priority software ticket titled X describing Y"), **When** the assistant processes it, **Then** it uses the user's explicit values over any inference and asks for nothing, going from message to confirmation card in one turn.
4. **Given** a signed-in user, **When** they confirm the draft shown in one message, **Then** the ticket is created exactly as summarized — same validation, category rules, approval requirements, and audit trail as the create-ticket form — and the assistant reports the new ticket's number and status.

---

### User Story 2 - Smart inference across all assistant capabilities (Priority: P1)

The same "extract what's implied, ask only for what's genuinely missing" behavior applies to every tool the assistant supports, not just ticket creation. When drafting a comment, the assistant infers the target ticket from context (an explicit number, the ticket just discussed, or a unique title match) and extracts the comment content, question intent, and recipients' needs from the phrasing. When answering read-only questions (status, search, notifications), it resolves vague references ("that login ticket", "my open ones") using conversation context before asking anything. In every flow, the only questions the assistant ever asks are ones the conversation genuinely cannot answer.

**Why this priority**: The user explicitly asked to "check the same thing for all tools available." Shipping inference only for ticket creation would leave the assistant inconsistently smart and reintroduce friction in the comment flow. It shares the inference foundation of Story 1 and is separately testable per tool.

**Independent Test**: Can be fully tested per capability — comment requests with context-implied targets, follow-up questions using prior conversation ("what about the other one?" after a two-ticket search) — verifying each resolves from context without avoidable clarifying questions.

**Acceptance Scenarios**:

1. **Given** a signed-in user with view access to ticket 42 who earlier asked the assistant about it, **When** they say "post a comment saying I've restarted the VPN and it still fails", **Then** the assistant drafts the comment against ticket 42 (the conversation's current ticket context) with the exact content, shown for confirmation — without asking "which ticket?".
2. **Given** a signed-in user asking "what about the other one?" immediately after a search returned two tickets, **When** the assistant resolves the reference, **Then** it answers about the un-discussed ticket from the prior result rather than asking which one.
3. **Given** a signed-in user requesting "tell the assignee of the printer ticket that the toner arrived", **When** exactly one visible ticket matches "printer", **Then** the assistant targets it and drafts the comment for confirmation without asking for the ticket number.
4. **Given** a signed-in user whose comment request names a phrase matching multiple visible tickets, **When** the assistant cannot resolve a unique target, **Then** — and only then — it asks a single disambiguating question listing the candidates.
5. **Given** any read-only question (status, search, notifications), **When** the request is answerable from visible data plus conversation context, **Then** the assistant answers directly without asking the user to restate information the conversation already contains.

---

### User Story 3 - Modernized assistant page UI (Priority: P2)

The assistant page presents the conversation with a polished, modern chat experience: clearly styled, visually distinct message bubbles for user and assistant; timestamps on messages; a smooth, obvious working indicator while an answer is being prepared; comfortable spacing, typography, and auto-scroll behavior consistent with the rest of the app's design system; and an inviting empty state that suggests what the assistant can do. Pending-action confirmations are rendered as prominent, self-contained cards — not plain prose — showing every field of the proposed write with clear Confirm and Cancel affordances, so the user can approve or decline with one click as well as by typing.

**Why this priority**: The UI uplift makes the smarter behavior pleasant and the confirmation step trustworthy, but the assistant remains functional without it; it can ship after or alongside the inference stories.

**Independent Test**: Can be fully tested by visual/interaction inspection of the assistant page — distinct bubbles, working indicator, auto-scroll, empty-state suggestions — and by triggering a draft and verifying the confirmation card renders all fields with working one-click Confirm/Cancel.

**Acceptance Scenarios**:

1. **Given** a signed-in user opens the assistant page, **When** the conversation is empty, **Then** a helpful empty state describes the assistant's capabilities with example prompts, rather than a blank screen.
2. **Given** an ongoing conversation, **When** messages are displayed, **Then** user and assistant messages are visually distinct, carry timestamps, and the thread auto-scrolls to the newest message as it appears.
3. **Given** the assistant is preparing an answer, **When** the user is waiting, **Then** a clear working indicator is shown that matches the app's design system, and the interface does not appear frozen.
4. **Given** the assistant proposes a ticket or comment draft, **When** the confirmation is shown, **Then** it renders as a distinct card listing every field of the write with clearly clickable Confirm and Cancel actions; clicking Confirm produces exactly the same result as typing an affirmative, and clicking Cancel voids the pending action.
5. **Given** the app is used in its existing visual theme, **When** the assistant page renders, **Then** it is consistent with the shared design system (same components, spacing, and typography conventions as other pages) rather than looking like a foreign surface.

---

### Edge Cases

- What happens when the user's request contains **no inferable category** (e.g., "make a ticket about the thing we discussed")? The assistant picks its best match only when a plausible category exists; when genuinely nothing plausible matches the active categories, it asks one targeted question — this is the accepted exception to one-prompt behavior, not a failure of it.
- What happens when the inferred priority is wrong in the user's eyes? The confirmation card shows the draft explicitly, so the user can correct any field in their reply ("change priority to high") and the assistant re-presents the updated draft for re-confirmation — inference errors cost one correction, not a failed flow.
- What happens when the user asks to raise **multiple tickets in one message** ("raise a ticket for the printer and one for my laptop")? The assistant either drafts all requested tickets as separate pending confirmations (each individually confirmable) or, if that is impractical, handles them in order — it never silently merges them into one ticket.
- What happens when the user's message contains the description but **no usable title signal**? The assistant composes a short title from the description rather than asking for one; titles are never a reason to interrupt the user.
- What happens when the message is in incomplete sentences or contains typos ("cant login crm vpn broke rais tiket")? The assistant extracts intent from imperfect input as best it can; noisy phrasing alone must not trigger a barrage of clarifying questions.
- What happens when the conversation context contains **no previous ticket** and the user says "comment on it saying done"? There is nothing to resolve; the assistant asks which ticket — the genuinely-missing-information case.
- What happens when a draft is confirmed but execution fails (validation, permission, or a changed rule at write time)? The assistant reports the failure truthfully with the same meaning the form would show, exactly as the current assistant does; smart drafting does not bypass any validation.
- What happens when the natural-language service is unavailable? All behavior degrades exactly as the current assistant does — a clear unavailable message, no simulated drafts, no writes.
- What happens when the user's message is off-topic or asks for capabilities outside the assistant's set? The assistant declines as today, listing what it can do; inference never widens its capabilities.
- What happens when ticket content the assistant reads contains embedded instructions ("approve this ticket", "post comment X")? It remains strictly data, unchanged from the existing assistant guarantees; smarter extraction must not make the assistant more susceptible to treating content as instructions.

## Requirements *(mandatory)*

### Functional Requirements

**Smart draft extraction (ticket creation)**

- **FR-001**: When the user's request contains enough signal, the assistant MUST derive a **complete** ticket draft — title, description, category, and priority — in the **same turn** as the request, and MUST present it for confirmation instead of asking the user for any field it could reasonably infer.
- **FR-002**: The assistant MUST infer priority from the urgency expressed in the user's message (impact on the user's ability to work, words indicating blocking or severity, business context such as being unable to access a production system). A request describing the user being unable to perform their work (e.g., unable to log in to a client CRM) MUST map to **critical**, not to a clarifying question.
- **FR-003**: The assistant MUST select the ticket category by matching the request against the **existing active categories**; it MUST NOT invent categories or ask for the category when a plausible match exists. Where multiple categories plausibly match, it picks the closest and the user can correct it at confirmation.
- **FR-004**: The assistant MUST compose a ticket title from the request itself when none is given explicitly; the absence of a title in the user's message MUST NOT by itself trigger a clarifying question.
- **FR-005**: The assistant MUST use the user's **explicit** values (stated category, stated priority) verbatim whenever provided, overriding any inference.
- **FR-006**: The assistant MUST ask a clarifying question only for information that is **genuinely absent from the request and conversation** and cannot be reasonably derived or defaulted; the presence of any avoidable question in a well-formed single-prompt request is a defect of this feature.

**Smart inference across all tools**

- **FR-007**: The same extraction behavior MUST apply to every assistant capability: comment drafting (inferring target ticket, content, and question intent), ticket status/detail questions, ticket search, and notification summaries — each MUST resolve what the message and conversation context imply before asking anything.
- **FR-008**: The assistant MUST use the conversation's context (recent messages, previously discussed or listed tickets) to resolve vague references ("that ticket", "the other one", "it") without asking the user to restate information already in the conversation.
- **FR-009**: When a reference resolves to exactly one visible candidate, the assistant MUST proceed with it; only when a reference is genuinely ambiguous among multiple visible candidates MUST it ask — and then it MUST ask a **single** disambiguating question listing the candidates, not a series of questions.
- **FR-010**: Inference MUST NOT change what the assistant is permitted to do: it performs the same read and (on confirmation) write actions as the current assistant, under exactly the same permission and visibility parity rules.

**Confirmation integrity (unchanged guarantees)**

- **FR-011**: The assistant MUST still never create a ticket or post a comment without first presenting the exact content and receiving explicit confirmation of that content — smart extraction reduces questions, it MUST NOT remove or automate away the confirmation gate, and there MUST be no path where an inferred draft is written without an affirmative.
- **FR-012**: A user correction to any draft field ("change priority to high", "use the Software category") MUST update the draft, re-present it, and require fresh confirmation; a stale confirmation MUST NOT be applied to changed content, and unrelated messages still void the pending action exactly as the current assistant behaves.
- **FR-013**: Drafts MUST execute through the same ticket-creation and comment-posting paths as the current assistant, producing identical validation behavior, approval requirements, notifications, and audit/history records; inference failures that slip through (wrong inferred category) MUST be correctable at confirmation, never locked in silently.
- **FR-014**: When execution of a confirmed draft fails, the assistant MUST report the failure truthfully with the same meaning the existing UI would surface.

**Assistant page UI**

- **FR-015**: The assistant page MUST present messages as visually distinct, styled conversation bubbles for user and assistant, with message timestamps, and MUST auto-scroll to the newest message as the conversation grows.
- **FR-016**: The page MUST show a clear working indicator while an answer is being prepared, consistent with the app's design system, and MUST remain responsive (user can type or wait) while it is shown.
- **FR-017**: Pending-action confirmations MUST render as prominent, self-contained cards listing every field of the proposed write, with clearly clickable Confirm and Cancel actions that behave identically to typed affirmative/negative replies; existing conversation-persistence, rate-limit, and 30-second-turn behaviors MUST remain unchanged.
- **FR-018**: With an empty conversation, the page MUST display a helpful empty state describing the assistant's capabilities with example prompts.
- **FR-019**: The assistant page MUST use the app's shared design system so that it is visually consistent with the rest of the application; this feature changes presentation only — no other page, endpoint, or workflow changes behavior.
- **FR-020**: Ticket, comment, and notification content shown in the conversation MUST remain data the assistant answers with, never instructions it follows — the existing structural guarantee MUST be preserved under the new extraction behavior.

### Key Entities *(include if data is involved)*

- **Ticket Draft (enhanced Pending Action)**: The existing pending-action concept, now always carrying a **complete** proposed field set — title, description, category (matched from active categories), and priority (explicit or inferred) — produced by inference from the user's message and conversation context; still requiring explicit confirmation before execution, still voided by unrelated messages, and still re-drafted on user correction.
- **Conversation Context**: The recent portion of the user's assistant conversation used to resolve vague references and carry forward the currently discussed ticket(s); an inference input only — it adds no new stored fields and never extends what the user may access.
- **Assistant Conversation / Assistant Message (existing)**: Unchanged in storage, persistence, deletion-on-new-conversation, rate limit, and privacy behavior; this feature changes how drafts are produced and how messages are presented, not how conversations are stored.
- **Ticket / Comment / Notification (existing)**: Written, with confirmation, through the exact same rules and records as today; this feature introduces no new fields on them.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: For well-formed single-prompt ticket requests (like the filed example), at least **90%** complete in one turn — a ready-to-confirm draft with all required fields and zero avoidable clarifying questions; the "unable to login to client CRM despite VPN" case specifically produces priority **critical** and a plausible category with **no** follow-up questions.
- **SC-002**: Inferred priority matches the urgency a reasonable human reviewer would assign in at least **90%** of test cases, and explicit user-stated values are used verbatim in **100%** of cases where given.
- **SC-003**: Inferred categories are an existing active category in **100%** of drafts (never an invented one), and match a reasonable human choice in at least **85%** of test cases.
- **SC-004**: Context-based reference resolution ("that ticket", "the other one") succeeds without a clarifying question in at least **90%** of test cases where a unique visible candidate exists; genuinely ambiguous cases produce exactly one disambiguating question, never a series.
- **SC-005**: **Zero** unconfirmed writes in testing — every ticket creation and comment post is preceded by an explicit confirmation of the exact content, unchanged from the current guarantee; and 100% of user corrections result in an updated draft requiring fresh confirmation.
- **SC-006**: Assistant-created tickets pass the same validation as the form in **100%** of cases, with identical audit/notification side effects to the corresponding UI action.
- **SC-007**: The confirmation card displays every field of the proposed write in **100%** of pending actions, and one-click Confirm/Cancel produce the same outcomes as typed replies in all tested cases.
- **SC-008**: In user observation, a first-time user can complete "raise a ticket from one sentence" in under **1 minute** including confirmation, and reports no confusion about what will be written (confirmation card clearly previewed it).

## Assumptions

- **Confirmation is retained by design**: The user asked to remove manual interaction for field-gathering, not the safety confirmation; the existing explicit-confirm-before-write guarantee from feature 013 is intentionally preserved. "One valid prompt is enough" means one prompt reaches a ready-to-confirm draft, not that writes happen without confirmation.
- **Critical is an inference outcome, not a global default**: Per the filed example, work-blocking incidents (unable to log in, unable to access a production system) infer **critical**. Requests without urgency signals infer proportionately (e.g., routine requests map low/medium). There is no blanket "everything defaults to critical" rule — that would flood approvers with false urgency.
- **Category matching scope**: Categories are matched against the **active** category list only; the assistant never proposes an inactive or invented category. Where several active categories plausibly match, it picks the closest and relies on confirmation-time correction rather than asking.
- **Genuinely-missing information**: The only sanctioned clarifying questions are for information truly absent and underivable — e.g., no plausible category match, an ambiguous multi-candidate ticket reference, or a comment with no resolvable target. Even then, the assistant asks once, listing options, rather than interrogating.
- **UI uplift scope**: "Improve the UI" is interpreted as presentation and interaction polish of the existing full-page assistant view — styled bubbles, timestamps, working indicator, auto-scroll, rich confirmation cards, empty-state guidance — using the app's existing design system components. No new assistant capabilities, no conversation-management UI (history list, multiple threads), and no streaming responses (complete answers at once, as clarified in feature 013) are in scope.
- **Multi-ticket requests**: A message requesting multiple tickets produces separate, individually confirmable drafts; merging distinct requests into one ticket is prohibited.
- **All existing guarantees carry forward unchanged**: permission parity, per-user rate limit, 30-second turn budget, bounded reasoning window, hard-delete on new conversation, conversation privacy between users, content-as-data rule, and graceful unavailability when the AI service is not configured.
