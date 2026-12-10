# Bug Fix: Assistant tool-calling loop sends orphan `tool` messages → OpenAI 400

- **Slug**: assistant-tool-message-400
- **Fixed**: 2026-12-10
- **Assessment**: ./assessment.md
- **Status**: applied

## Summary

The tool-calling loop in `_run_turn` now echoes the model's `tool_calls` array on the follow-up assistant message and attaches the matching `tool_call_id` to each `role:"tool"` result message, preserving tool-call identity through `AssistantToolCall.call_id`. This satisfies OpenAI's strict pairing validation, so tool-using turns no longer fail with the 400 ("messages with role 'tool' must be a response to a preceeding message with 'tool_calls'").

## Changes

| File | Change | Notes |
|------|--------|-------|
| `backend/app/services/openai_client_adapter.py` | modified | `AssistantToolCall` gains `call_id: str` (populated from SDK `tc.id`); `assistant_chat` message annotation widened to `list[dict[str, Any]]` |
| `backend/app/services/assistant_service.py` | modified | `_run_turn` appends the assistant step with an echoed `tool_calls` array (`id`/`type`/`function`) and each tool result with `tool_call_id` (deprecated bare `name` key dropped); `_chat`/`_model_messages` annotations widened to `dict[str, Any]`; `typing.Any` imported |
| `backend/tests/unit/test_assistant_service.py` | modified + added test | `_script_turn` and new-test stubs expose `call_id`; added pairing regression test |
| `backend/tests/unit/test_assistant_tools.py` | modified | tool-call stubs expose `call_id` |
| `backend/tests/unit/test_openai_client_adapter.py` | modified | `test_assistant_chat_parses_tool_calls` pins `call_id == "call_1"` |
| `backend/tests/integration/test_assistant_mutations.py` | modified | tool-call stub exposes `call_id` |
| `backend/tests/integration/test_assistant_permission_parity.py` | modified | tool-call stub exposes `call_id` |

## Diff Highlights

`assistant_service._run_turn` — the core hunk:

```python
messages.append(
    {
        "role": "assistant",
        "content": result.content or "",
        "tool_calls": [
            {"id": call.call_id, "type": "function",
             "function": {"name": call.name, "arguments": call.arguments}}
            for call in result.tool_calls
        ],
    }
)
for call in result.tool_calls:
    tool_result = await assistant_tools.execute_tool(db, user, call.name, call.arguments)
    messages.append({"role": "tool", "tool_call_id": call.call_id, "content": tool_result})
```

Adapter now carries the id the API requires for pairing:

```python
class AssistantToolCall(BaseModel):
    call_id: str
    name: str
    arguments: str
```

## Tests Added or Updated

- `backend/tests/unit/test_assistant_service.py::test_tool_loop_pairs_tool_messages_with_tool_calls` — regression test: drives a real `get_my_notifications` tool turn through `send_message` and asserts that every `role:"tool"` message is immediately preceded by an assistant message whose echoed `tool_calls` array contains the matching id, and that the echo uses OpenAI's exact expected shape (`id`/`type`/`function.name`/`function.arguments`).
- `backend/tests/unit/test_openai_client_adapter.py::test_assistant_chat_parses_tool_calls` — now pins `call_id == "call_1"` (id propagation from the SDK response).
- All `SimpleNamespace` tool-call stubs across the four affected test files updated to expose `call_id` (they stub the `_chat` seam directly and bypass the pydantic model).

## Local Verification

- `pytest tests/unit/test_assistant_service.py tests/unit/test_assistant_tools.py tests/integration/test_assistant_api.py tests/integration/test_assistant_mutations.py tests/integration/test_assistant_permission_parity.py` → **56 passed** (includes the new regression test).
- `pytest tests/unit/test_openai_client_adapter.py` → 10 passed, 3 failed — the 3 failures are the **known pre-existing** SDK error-construction failures documented in CLAUDE.md (`test_sdk_timeout_maps_to_ai_timeout`, `test_connectivity_error_maps_to_ai_unavailable`, `test_api_error_maps_to_ai_unavailable`; they fail while building `APITimeoutError`/`APIError` mocks, before any changed code runs).
- `mypy app` → **Success: no issues found in 62 source files**.
- No frontend/OpenAPI impact (service-layer only) — no `npm run generate-api` needed.

## Deviations from Assessment

- **Scope expansion (test files)**: the assessment listed only `test_assistant_service.py` and `test_openai_client_adapter.py`; three additional test files (`test_assistant_tools.py`, `test_assistant_mutations.py`, `test_assistant_permission_parity.py`) contained `_chat`-seam `SimpleNamespace` tool-call stubs that lacked the id and would have crashed with `AttributeError` under the fix. Their stubs were updated to expose `call_id` — mechanical, no behavior change. Logged here per the guardrails.
- Assessment was otherwise accurate: root cause, fix shape, and "no migration/OpenAPI impact" all held.

## Follow-ups

- Live-verify on the running dev server: send a tool-triggering message on `/assistant` (e.g. "show my open tickets") and confirm the log no longer shows the 400 and the reply is grounded in tool data.
- From the assessment's Risks: with tool loops now actually completing, watch the 30 s turn budget and intra-turn token growth (the 40-message window bounds only persisted history, not the transient intra-turn list).
