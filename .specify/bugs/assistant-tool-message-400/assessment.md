# Bug Assessment: Assistant tool-calling loop sends orphan `tool` messages → OpenAI 400

- **Slug**: assistant-tool-message-400
- **Created**: 2026-12-10
- **Source**: pasted text (server log + repro curl against `POST /api/assistant/messages` with `{"content":"Hi"}`)
- **Verdict**: valid
- **Severity**: high

## Report (verbatim or summarized)

User reported, when using the Assistant page:

```
GET /api/assistant/messages HTTP/1.1" 200 OK
Assistant AI failure for user 99: OpenAI API error: Error code: 400 - Invalid parameter: messages with role 'tool' must be a response to a preceeding message with 'tool_calls'.
POST /api/assistant/messages HTTP/1.1" 201 Created
GET /api/assistant/messages HTTP/1.1" 200 OK
```

The POST succeeds (201) but the assistant reply is the generic fallback ("Sorry — I could not answer right now. Please try again in a moment."), because the 400 is swallowed by `send_message`'s `AiError` handler.

## Symptom

Whenever the model requests a tool call during an assistant turn, the *second* `_chat` call inside the turn's tool-calling loop is rejected by OpenAI with HTTP 400 (`messages with role 'tool' must be a response to a preceeding message with 'tool_calls'`). Expected: the tool result is accepted and the turn completes with a real answer. Observed: every tool-using turn degrades to the honest-failure reply — the assistant is effectively incapable of using any tool.

## Reproduction

1. Sign in, open `/assistant` with a configured `OPENAI_API_KEY`.
2. Send any message that induces the model to call a read/draft tool (e.g. "show me my open tickets" → `search_tickets`). Even "Hi" can trigger it depending on the model's first response (`[NEEDS CLARIFICATION: exact user utterance for user 99; the curl shows `{"content":"Hi"}`]).
3. Server log shows `Assistant AI failure for user <id>: OpenAI API error: Error code: 400 - Invalid parameter: messages with role 'tool' must be a response to a preceeding message with 'tool_calls'.`
4. The turn's persisted assistant message is the generic failure text.

## Suspected Code Paths

- `backend/app/services/assistant_service.py:313-336` (`_run_turn`) — **primary defect**. After receiving `result.tool_calls`, it appends `{"role": "assistant", "content": ...}` **without the `tool_calls` field**, then appends `{"role": "tool", "content": ..., "name": ...}` **without `tool_call_id`**. The OpenAI Chat Completions API requires the follow-up assistant message to echo the `tool_calls` (each with its `id`), and each `role:"tool"` message to carry the matching `tool_call_id`.
- `backend/app/services/openai_client_adapter.py:108-112` (`AssistantToolCall`) — drops `tc.id` when converting the SDK response, so the service cannot reference the tool-call id even if it wanted to.
- `backend/app/services/openai_client_adapter.py:122-155` (`assistant_chat`) — passes messages through verbatim; not itself wrong, but the type it returns makes correct construction impossible.
- `backend/tests/unit/test_assistant_service.py:33-41, 210-230` — `_chat` is stubbed with `SimpleNamespace`, so the loop is tested for control flow but the constructed message shapes are never validated against the real API contract, which is why this slipped through.

## Root Cause Hypothesis

**Confidence: high.** The intra-turn loop in `_run_turn` reconstructs the assistant message from `AssistantChatResult` as a plain text message (`role: assistant`, `content` only) and follows it with `role: "tool"` messages keyed only by the deprecated `name` field. OpenAI validates strict pairing: a `tool` message must immediately follow an assistant message that carries the corresponding `tool_calls` array with matching `id`s. Because neither the pairing assistant message nor the ids are emitted, the second `_chat` call of the loop (the one that carries the tool results) is rejected with exactly the reported 400. Note this is purely intra-turn — persisted thread rows only store `user`/`assistant` text roles (`AssistantMessageRole`), so replayed history across turns is clean; the corruption exists only inside `_run_turn`'s transient `messages` list. This makes every tool-using turn fail, i.e. core feature-013 functionality (search tickets, get ticket, notifications, drafts) never works end-to-end against the real API.

## Proposed Remediation

**Preferred**: preserve tool-call identity through the loop.

1. Extend `AssistantToolCall` with the SDK's tool-call id (e.g. `call_id: str` populated from `tc.id`) in `openai_client_adapter.py`.
2. In `_run_turn` (`assistant_service.py`), when appending the assistant step, include the `tool_calls` array in OpenAI's expected shape:
   ```python
   {"role": "assistant", "content": result.content or "",
    "tool_calls": [{"id": c.call_id, "type": "function",
                    "function": {"name": c.name, "arguments": c.arguments}}
                   for c in result.tool_calls]}
   ```
3. Append each tool result with `{"role": "tool", "tool_call_id": c.call_id, "content": tool_result}` (drop the deprecated bare `name` key; keep it optional if desired).
4. Update the `_chat` stub shape in `tests/unit/test_assistant_service.py` (and `test_assistant_tools.py` if it stubs too) so fake tool-call objects expose `id`; add an assertion that the second `_chat` call's message list contains the pairing assistant message with `tool_calls` and `role:"tool"` entries with matching `tool_call_id`s — this is the regression test the constitution requires.

**Alternatives**:
- Flatten multi-tool turns: instead of echoing tool_calls, summarize each tool result into a synthetic `user`/`system`-style message. *Rejected*: fights the API contract, loses reasoning fidelity, and is more invasive than carrying ids.
- Treat tool messages as un-replayable and restart the window from scratch each iteration. *Rejected*: discards the model's own intermediate reasoning, degrades answer quality, still needs id pairing within a single iteration when the model requests multiple tools.

**Files likely to change**:
- `backend/app/services/openai_client_adapter.py` (add `call_id` to `AssistantToolCall`)
- `backend/app/services/assistant_service.py` (`_run_turn` message construction)
- `backend/tests/unit/test_assistant_service.py` (stub shape + new regression assertions)
- `backend/tests/unit/test_openai_client_adapter.py` (if `AssistantToolCall` construction is asserted anywhere)

## Risks & Considerations

- After the fix, tool loops actually execute — tool-result sizes (e.g. `search_tickets` payloads) now reach the model regularly; watch the 30 s turn budget and token window (`REASONING_WINDOW_MESSAGES = 40` only bounds persisted history, not intra-turn growth). Not a blocker, but worth a follow-up look.
- Stub-shape change touches many existing unit tests; they should be updated in the same change to keep the suite green (mind the known pre-existing failures listed in CLAUDE.md — don't conflate them with new ones).
- No schema/migration/OpenAPI changes — purely service-layer, so no `npm run generate-api` or Alembic step needed.

## Open Questions

- [NEEDS CLARIFICATION: the exact utterance that triggered the first tool call for user 99 — not needed for the fix; any tool-triggering message reproduces it.]
