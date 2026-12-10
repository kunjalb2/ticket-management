# Research: Assistant Smart Drafting & UI Polish

Feature: 014-assistant-smart-drafting | Date: 2026-12-10

## D1: Root cause of the filed issue ("assistant asks for category and priority")

**Decision**: Fix at the prompt/tool-description layer of the existing feature-013 pipeline — no pipeline restructuring.

**Findings** (verified in code, `backend/app/services/assistant_tools.py` and `assistant_service.py`):
1. `propose_ticket`'s tool description instructs: *"Call only when all required details (description, category_id, priority) are known; otherwise ask the user first."* The model obeys literally → it asks for category and priority.
2. The model has **no way to know the categories**: `propose_ticket` requires `category_id: integer`, but no tool lists categories. Even a willing model could not match "unable to login to client CRM" to a category ID.
3. Nothing in the system prompt establishes inference rules for priority; the only guidance is the generic "if ambiguous, ask".

**Rationale**: The turn pipeline (rate limit → tool loop → pending action → deterministic execution) is sound and constitution-aligned; only the model's instructions and grounding are wrong. Changing the pipeline for this would violate Principle I.

**Alternatives considered**:
- *Two-stage extraction service (deterministic pre-parser before the model)* — rejected: duplicates the model's core competence, adds an abstraction layer, cannot outperform the model on natural language, violates Simplicity First.
- *Fine-tuning / structured output modes* — rejected: overkill, and zero-new-settings directive rules out model changes.

## D2: Category grounding — new `list_categories` read tool

**Decision**: Add a fourth read tool, `list_categories`, returning the **active** categories (`id`, `name`) via the existing `category_service.list_categories(db)` (already supports `include_inactive=False` default).

**Rationale**:
- Read tools are the established grounding pattern (feature 013 research D1/D2): the model grounds on data markers, never invents facts. Category matching now grounds on the *real* category list → the assistant can never propose an invented or inactive category (spec SC-003).
- Delegating to the existing service keeps visibility parity trivially correct (categories are global, non-sensitive).
- Tool descriptions for `propose_ticket` change from "ask when not known" to: **match the user's request to the closest active category yourself (call `list_categories` first); choose priority yourself from the urgency in the request; call `propose_ticket` with your best complete draft — never ask the user for category or priority unless no plausible category exists.**

**Alternatives considered**:
- *Inject the category list into the system prompt at turn time* — rejected: prompt bloat on every turn, risks staleness within a turn, and conflates grounding data with behavioral rules; a tool call keeps the existing pattern and is one cheap read.
- *Let `propose_ticket` accept a category *name* and resolve server-side* — rejected: silently fuzzy-matching names server-side hides the model's grounding step and widens the draft schema (= contract change) for no benefit.

## D3: Priority inference rules (spec FR-002, SC-002)

**Decision**: Encode the inference mapping in the system prompt as behavioral rules (in-code product constants, per the feature-013 directive of zero new settings):

- User **explicitly states** a priority → use it verbatim (FR-005).
- Request describes being **blocked from working / locked out of a production or client system** (e.g., "unable to login to client CRM even on VPN") → **critical**.
- Request describes **degraded but working** state, deadlines, or elevated impact → high.
- Routine requests, questions, no urgency signals → low or medium.

**Rationale**: The filed example maps to critical because the *user cannot do their work* — this is inference from impact, not a blanket default (spec Assumptions). Prompt rules keep the mapping inspectable and testable via the adapter seam.

**Alternatives considered**:
- *Default everything to critical* — rejected: floods approvers with false urgency; the user's words "default priority should be critical" are honored as the inference outcome for their example class, documented as such in the spec's Assumptions.
- *New env setting for a "default priority"* — rejected: zero-new-settings directive; priority is always inferred, never defaulted blindly.

## D4: One-click Cancel — deterministic cancellation replies

**Decision**: Add `CANCELLATION_REPLIES` (frozenset: {"cancel", "no", "don't", "discard", "never mind", "forget it"}) handled **deterministically** in `send_message`, mirroring the existing `AFFIRMATIVE_REPLIES` pattern: a cancel voids the pending action, stores an honest assistant reply ("OK — I've dropped that draft."), and does **not** invoke the model.

**Rationale**: Today any non-affirmative reply voids the pending action but then runs a full model turn — wasteful and unpredictable for an explicit "cancel". The PendingActionCard's Cancel button sends `"cancel"`, giving one-click behavior identical in effect to typing. Fail-safe: anything not in the set behaves exactly as today (voids pending, goes to the model). The Confirm button sends `"confirm"` (already in `AFFIRMATIVE_REPLIES`) → deterministic execution path, zero model involvement. **No write path changes** — confirmation still required (FR-011).

**Alternatives considered**:
- *Dedicated API endpoint `POST /api/assistant/pending-action/cancel`* — rejected: contract change for something the message channel already expresses; violates the no-contract-change goal and adds an endpoint for a conversational act.

## D5: Multi-ticket requests in one message (spec Edge Case)

**Decision**: The single-pending-action invariant (feature 013 research D3/D6) is preserved. The system prompt instructs: when the user requests multiple tickets, draft **the first one**, say the remaining ones are queued, and after confirmation continue with the next. The card shows one draft at a time; each is individually confirmed.

**Rationale**: One-pending-per-user is what makes deterministic confirmation unambiguous; relaxing it to a queue of pending actions adds state-machine complexity for a rare case (Principle I). Sequential handling satisfies the spec's "either separately confirmable or handled in order" clause via the second option.

## D6: "Title" in the spec vs. no title field in the domain

**Decision**: Map spec FR-004 ("compose a ticket title from the request") to composing a **well-formed description**: this domain's tickets have no title field — `TicketDraftPayload` mirrors `TicketCreate` (description + category + priority), a deliberate feature-013 decision. The model is instructed to open the draft description with a concise one-line problem statement followed by the user's own words and inferred context.

**Rationale**: Adding a title field would be a schema/migration/contract change far beyond this feature's scope and would drift from the create form (constitution IV). The spec's intent — "the assistant composes structure the user didn't give, instead of asking" — is fully satisfied by description composition. Recorded here as a deliberate spec-interpretation deviation for `/speckit-analyze` to trace.

## D7: Assistant page UI uplift (spec FR-015–FR-019)

**Decision**: Uplift the three existing components using the app's established patterns (inline Tailwind utility classes matching the shell/design system — same approach as `DashboardPage`/`NotificationsPage`; `Card`/`Button` primitives where they fit):

- **MessageList**: distinct user/assistant bubbles (already present) + **timestamps** (`lib/format.ts` formatting), auto-scroll-to-bottom on new messages (ref + effect on message count), improved empty state with clickable example-prompt chips that send the prompt.
- **PendingActionCard**: prominent card listing **every field** of the draft — for tickets: description, category name, priority badge; for comments: ticket number, body, question flag — plus **Confirm** and **Cancel** `Button`s wired to `send.mutate("confirm")` / `send.mutate("cancel")`. Category name resolved client-side via the existing categories query (display-only; SC-007 "shows every field" is satisfied without contract change, D8).
- **AssistantPage**: clearer header with New-conversation button, polished "Thinking…" working indicator (animated, aria-live), sticky composer.

**Alternatives considered**:
- *Streaming responses / typing indicator tickers* — rejected: feature 013 clarification explicitly chose complete-at-once answers.
- *New design-system chat components (ChatBubble etc.)* — rejected: one consuming surface; inline styles keep it deletable (Principle I).

## D8: Zero OpenAPI contract change

**Decision**: No endpoint, request/response schema, or type change. Verified consequences: `npm run generate-api` not needed; frontend types unchanged. Category *name* on the confirmation card comes from the existing `GET /api/categories` data the frontend already queries elsewhere (feature 002 views), not from the assistant contract.

**Rationale**: The confirmation card must display exactly what will be written — `category_id` identifies it uniquely; the name is presentation. Any assistant-contract change would trigger contract-gate machinery for zero functional gain.

**Risk noted**: if a draft's category were deleted/inactivated between draft and render, the name lookup misses → card falls back to showing `Category #<id>`. Acceptable: the category remains valid for creation checks at execution time, and the user sees an honest identifier.

## D9: Testing strategy (Constitution III — test-first)

**Decision**:
- **Backend unit** (`test_assistant_tools.py`): `list_categories` returns active categories only; `propose_ticket` accepts a complete inferred draft without user interaction (tool contract says derive, don't ask); cancel/affirmative set membership.
- **Backend unit** (`test_assistant_service.py`): cancellation reply voids pending action deterministically without a model call (`_chat` seam asserts zero invocations); affirmative still executes; unrelated message still voids (regression).
- **Backend integration** (`test_assistant_api.py`): **regression test for the filed bug** — single prompt "raise a new ticket as I am unable to login to client crm even if connected to VPN" against a scripted adapter producing a grounded draft → response contains a pending action with critical priority and the matched category, and the assistant message asks **no** clarifying question about category/priority.
- **Frontend** (`PendingActionCard.test.tsx`, `AssistantPage.test.tsx`): card renders all draft fields incl. category name and priority; Confirm sends the affirmative mutation; Cancel sends the cancellation mutation; empty state renders example chips that send prompts; timestamps render; working indicator present.
- Existing feature-013 tests must stay green (excluding documented pre-existing failures), proving the confirmation gate, void-on-unrelated-message, rate limit, and permission parity are unchanged.

**Rationale**: The adapter seam (`_chat`) and tool-seam patterns from feature 013 make prompt-behavior testable without a live model; the scripted-adapter integration test directly encodes SC-001's filed example.
