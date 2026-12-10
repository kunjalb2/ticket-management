# Bug Verification: Assistant tool-calling loop sends orphan `tool` messages → OpenAI 400

- **Slug**: assistant-tool-message-400
- **Tested**: 2026-12-10
- **Assessment**: ./assessment.md
- **Fix**: ./fix.md
- **Result**: verified

## Summary

The bug no longer reproduces — a live, tool-triggering message against the running backend returned a grounded answer (proof the second `_chat` completion carrying the tool result succeeded), where pre-fix it degraded to the honest-failure reply. New regression tests pass, the full backend suite shows zero new failures versus the documented baseline, and mypy strict is clean.

## Checks Performed

| Check | Command / Action | Result | Notes |
|-------|------------------|--------|-------|
| Reproduction (post-fix, live) | `POST /api/assistant/messages` on running :8000 backend with report's `tm_session` cookie, content "How many unread notifications do I have?" (consent given by user) | **pass** | Reply: "You have no unread notifications at the moment. Is there anything else you would like help with?" — grounded in `get_my_notifications` tool data; no `Assistant AI failure` 400 logged, no fallback text |
| New / updated tests | `pytest tests/unit/test_assistant_service.py::test_tool_loop_pairs_tool_messages_with_tool_calls tests/unit/test_openai_client_adapter.py::test_assistant_chat_parses_tool_calls` | **pass** | 2 passed — pairing regression test + id-parsing pin |
| Regression suite (assistant scopes) | `pytest tests/unit/test_assistant_service.py tests/unit/test_assistant_tools.py tests/integration/test_assistant_{api,mutations,permission_parity}.py` | **pass** | 56 passed |
| Full backend suite | `pytest -q` | **pass** (at baseline) | 455 passed, 12 failed — exactly the 12 documented pre-existing failures in CLAUDE.md (9 AI-assignment greenlet + 3 adapter error-construction); zero new |
| Lint / type-check | `mypy app` | **pass** | Success: no issues found in 62 source files |
| Frontend type gate | `npx tsc --noEmit` | skipped | No frontend/OpenAPI changes in the fix (service-layer only), per assessment & fix report |

## Output Excerpts

Live reproduction response (the original symptom's automated equivalent — a tool-using turn completing end-to-end):

```json
{"user_message":{"id":17,"role":"user","content":"How many unread notifications do I have?"},
 "assistant_message":{"id":18,"role":"assistant",
   "content":"You have no unread notifications at the moment. Is there anything else you would like help with?"},
 "pending_action":null}
```

Pre-fix, this turn produced `Assistant AI failure for user 99: ... 400 - Invalid parameter: messages with role 'tool' ...` and the reply "Sorry — I could not answer right now." The grounded specificity of the new reply (an unread count claim that requires tool data, per system-prompt rule 1) demonstrates the tool result reached and was accepted by the second completion.

Full suite tail: `12 failed, 455 passed in 230.65s` — failure list matches CLAUDE.md's known-pre-existing set line for line.

## Residual Risks

- Verification ran against the dev server with `uvicorn --reload`, so the running process had the fix; a deployment that doesn't reload would need a restart (Docker rebuild path already documented in the runbook).
- Multi-tool turns (model requesting 2+ tool calls in one iteration) are covered by the pairing logic (per-call ids) but the regression test drives a single-tool turn; behavior for batched tool_calls follows the same code path.
- Assessment follow-up stands: intra-turn token growth and the 30 s budget are now exercised on every tool turn — worth watching under real usage.

## Recommendation

Close the bug — verified end-to-end (live reproduction + regression tests + type gate), with no new failures in the full suite. Note for the user: the live check appended two messages (ids 17/18) to that user's assistant thread; "New conversation" on `/assistant` clears them if undesired.
