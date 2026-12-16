"""Unit tests for the OpenAI client adapter (feature 004, research D1/D9).

The SDK is stubbed at the module seam — no live API call happens here, and
`app.services.openai_client_adapter` stays the only import site of `openai`
in application code.
"""

from typing import Any

import pytest
from openai import APIConnectionError, APITimeoutError, APIError

from app.core.config import get_settings
from app.schemas.ai_recommendation import (
    CandidateProfile,
    RecommendationResponse,
)
from app.services import openai_client_adapter as adapter


def candidate(member_id: int = 9) -> CandidateProfile:
    return CandidateProfile(
        member_id=member_id,
        full_name="Sam Osei",
        skills=["mysql", "performance"],
        years_experience=5,
        bio="Database specialist.",
    )


def completion_with(parsed: Any) -> Any:
    """A stand-in for the SDK parsed-completion shape."""
    from types import SimpleNamespace

    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(parsed=parsed))]
    )


def valid_response(member_id: int = 9) -> RecommendationResponse:
    return RecommendationResponse.model_validate(
        {
            "recommended_member_id": member_id,
            "confidence": 0.87,
            "reasoning": "Database depth.",
            "ranked_alternatives": [],
        }
    )


class Recorder:
    """Stands in for the SDK client class; records and replays an outcome."""

    def __init__(self) -> None:
        self.init_kwargs: dict[str, Any] | None = None
        self.parse_kwargs: dict[str, Any] | None = None
        self.create_kwargs: dict[str, Any] | None = None
        self.outcome: Any = None

    def set_outcome(self, outcome: Any) -> Any:
        self.outcome = outcome
        return outcome

    def client_class(self) -> type:
        recorder = self

        class _Completions:
            async def parse(self, **kwargs: Any) -> Any:
                recorder.parse_kwargs = kwargs
                if isinstance(recorder.outcome, Exception):
                    raise recorder.outcome
                return recorder.outcome

            async def create(self, **kwargs: Any) -> Any:
                recorder.create_kwargs = kwargs
                if isinstance(recorder.outcome, Exception):
                    raise recorder.outcome
                return recorder.outcome

        class _Chat:
            def __init__(self) -> None:
                self.completions = _Completions()

        class _Client:
            def __init__(self, **kwargs: Any) -> None:
                recorder.init_kwargs = kwargs
                self.chat = _Chat()

        return _Client


@pytest.fixture
def recorder() -> Recorder:
    return Recorder()


@pytest.fixture
def scripted(recorder: Recorder, monkeypatch: pytest.MonkeyPatch):
    """Patch the adapter's AsyncOpenAI seam; returns the outcome setter."""
    monkeypatch.setattr(adapter, "AsyncOpenAI", recorder.client_class())
    return recorder.set_outcome


@pytest.fixture(autouse=True)
def ai_settings(monkeypatch: pytest.MonkeyPatch):
    """Enable the AI flow with recognizable settings values."""
    settings = get_settings()
    monkeypatch.setattr(settings, "openai_api_key", "test-key", raising=False)
    monkeypatch.setattr(settings, "openai_model", "test-model-9", raising=False)
    monkeypatch.setattr(
        settings, "openai_timeout_seconds", 3.25, raising=False
    )


@pytest.mark.asyncio
async def test_happy_path_returns_parsed_response(
    recorder: Recorder, scripted
) -> None:
    scripted(completion_with(valid_response(member_id=42)))
    result = await adapter.recommend(
        "Bug", "MySQL queries time out", [candidate(member_id=42)]
    )
    assert isinstance(result, RecommendationResponse)
    assert result.recommended_member_id == 42


@pytest.mark.asyncio
async def test_settings_values_are_used(recorder: Recorder, scripted) -> None:
    scripted(completion_with(valid_response()))
    await adapter.recommend("Bug", "desc", [candidate()])
    assert recorder.init_kwargs is not None
    assert recorder.init_kwargs["api_key"] == "test-key"
    assert recorder.init_kwargs["timeout"] == 3.25
    assert recorder.parse_kwargs is not None
    assert recorder.parse_kwargs["model"] == "test-model-9"
    assert recorder.parse_kwargs["temperature"] == 0


@pytest.mark.asyncio
async def test_prompt_carries_category_description_and_candidates(
    recorder: Recorder, scripted
) -> None:
    scripted(completion_with(valid_response()))
    await adapter.recommend("Bug", "MySQL is slow", [candidate()])
    assert recorder.parse_kwargs is not None
    serialized = str(recorder.parse_kwargs["messages"])
    assert "Bug" in serialized
    assert "MySQL is slow" in serialized
    assert "Sam Osei" in serialized
    assert "mysql" in serialized


@pytest.mark.asyncio
async def test_sdk_timeout_maps_to_ai_timeout(
    recorder: Recorder, scripted
) -> None:
    scripted(APITimeoutError(request=Any))  # type: ignore[arg-type]
    with pytest.raises(adapter.AiTimeout):
        await adapter.recommend("Bug", "desc", [candidate()])


@pytest.mark.asyncio
async def test_connectivity_error_maps_to_ai_unavailable(
    recorder: Recorder, scripted
) -> None:
    scripted(APIConnectionError(request=Any))  # type: ignore[arg-type]
    with pytest.raises(adapter.AiUnavailable):
        await adapter.recommend("Bug", "desc", [candidate()])


@pytest.mark.asyncio
async def test_api_error_maps_to_ai_unavailable(
    recorder: Recorder, scripted
) -> None:
    scripted(APIError(message="boom", request=Any, body=None))  # type: ignore[arg-type]
    with pytest.raises(adapter.AiUnavailable):
        await adapter.recommend("Bug", "desc", [candidate()])


@pytest.mark.asyncio
async def test_refusal_maps_to_ai_invalid_response(
    recorder: Recorder, scripted
) -> None:
    scripted(completion_with(None))  # refusal / no parsed payload
    with pytest.raises(adapter.AiInvalidResponse):
        await adapter.recommend("Bug", "desc", [candidate()])


@pytest.mark.asyncio
async def test_wrong_payload_type_maps_to_ai_invalid_response(
    recorder: Recorder, scripted
) -> None:
    scripted(completion_with({"unexpected": "shape"}))
    with pytest.raises(adapter.AiInvalidResponse):
        await adapter.recommend("Bug", "desc", [candidate()])


# --- feature 013: assistant_chat (T006) --------------------------------------------


def completion_with_create(content: Any = None, tool_calls: Any = None) -> Any:
    """A stand-in for the SDK create() completion shape."""
    from types import SimpleNamespace

    message = SimpleNamespace(content=content, tool_calls=tool_calls)
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def tool_call(name: str, arguments: str) -> Any:
    from types import SimpleNamespace

    return SimpleNamespace(
        id="call_1", type="function",
        function=SimpleNamespace(name=name, arguments=arguments),
    )


@pytest.mark.asyncio
async def test_assistant_chat_sends_model_messages_and_tools(
    recorder: Recorder, scripted
) -> None:
    scripted(completion_with_create(content="Answer text."))
    result = await adapter.assistant_chat(
        [{"role": "user", "content": "hi"}],
        [{"type": "function", "function": {"name": "get_ticket"}}],
    )
    kwargs = recorder.create_kwargs
    assert kwargs["model"] == "test-model-9"
    assert kwargs["messages"] == [{"role": "user", "content": "hi"}]
    assert kwargs["tools"] == [
        {"type": "function", "function": {"name": "get_ticket"}}
    ]
    assert result.content == "Answer text."
    assert result.tool_calls == []


@pytest.mark.asyncio
async def test_assistant_chat_parses_tool_calls(
    recorder: Recorder, scripted
) -> None:
    scripted(
        completion_with_create(
            content=None,
            tool_calls=[tool_call("get_ticket", '{"ticket_id": 42}')],
        )
    )
    result = await adapter.assistant_chat([{"role": "user", "content": "q"}], [])
    assert result.content is None
    assert len(result.tool_calls) == 1
    assert result.tool_calls[0].call_id == "call_1"
    assert result.tool_calls[0].name == "get_ticket"
    assert result.tool_calls[0].arguments == '{"ticket_id": 42}'


@pytest.mark.asyncio
async def test_assistant_chat_empty_tools_not_sent(
    recorder: Recorder, scripted
) -> None:
    scripted(completion_with_create(content="plain"))
    await adapter.assistant_chat([{"role": "user", "content": "q"}], [])
    assert "tools" not in recorder.create_kwargs


@pytest.mark.asyncio
async def test_assistant_chat_timeout_raises_typed_error(
    recorder: Recorder, scripted
) -> None:
    scripted(APITimeoutError(__import__("httpx").Request("POST", "http://x")))
    with pytest.raises(adapter.AiTimeout):
        await adapter.assistant_chat([{"role": "user", "content": "q"}], [])


@pytest.mark.asyncio
async def test_assistant_chat_api_error_raises_typed_error(
    recorder: Recorder, scripted
) -> None:
    import httpx

    scripted(APIError("boom", request=httpx.Request("POST", "http://x"), body=None))
    with pytest.raises(adapter.AiUnavailable):
        await adapter.assistant_chat([{"role": "user", "content": "q"}], [])


# --- feature 015: triage_suggest (T002) ---------------------------------------------


def triage_completion(parsed: Any) -> Any:
    """A stand-in for the SDK parsed-completion shape for triage calls."""
    from types import SimpleNamespace

    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(parsed=parsed))]
    )


def triage_draft(**parts: Any) -> Any:
    from app.schemas.triage import TriageSuggestionDraft

    return TriageSuggestionDraft.model_validate(parts)


@pytest.mark.asyncio
async def test_triage_suggest_sends_structured_format_and_temperature(
    recorder: Recorder, scripted
) -> None:
    from app.schemas.triage import TriageSuggestionDraft

    scripted(triage_completion(triage_draft(category="Network", priority="high")))
    result = await adapter.triage_suggest(
        "VPN drops every morning", ["Network", "Hardware", "Access"]
    )
    assert isinstance(result, TriageSuggestionDraft)
    assert result.category == "Network"
    assert result.priority == "high"
    assert recorder.parse_kwargs is not None
    assert recorder.parse_kwargs["model"] == "test-model-9"
    assert recorder.parse_kwargs["temperature"] == 0
    assert recorder.parse_kwargs["response_format"] is TriageSuggestionDraft


@pytest.mark.asyncio
async def test_triage_suggest_prompt_carries_description_and_categories_as_data(
    recorder: Recorder, scripted
) -> None:
    scripted(triage_completion(triage_draft()))
    await adapter.triage_suggest(
        "VPN drops every time I connect from home", ["Network", "Hardware"]
    )
    assert recorder.parse_kwargs is not None
    serialized = str(recorder.parse_kwargs["messages"])
    assert "VPN drops every time I connect from home" in serialized
    assert "Network" in serialized
    assert "Hardware" in serialized


@pytest.mark.asyncio
async def test_triage_suggest_timeout_maps_to_ai_timeout(
    recorder: Recorder, scripted
) -> None:
    import httpx

    scripted(APITimeoutError(request=httpx.Request("POST", "http://x")))
    with pytest.raises(adapter.AiTimeout):
        await adapter.triage_suggest("desc", ["Network"])


@pytest.mark.asyncio
async def test_triage_suggest_api_error_maps_to_ai_unavailable(
    recorder: Recorder, scripted
) -> None:
    import httpx

    scripted(APIError("boom", request=httpx.Request("POST", "http://x"), body=None))
    with pytest.raises(adapter.AiUnavailable):
        await adapter.triage_suggest("desc", ["Network"])


@pytest.mark.asyncio
async def test_triage_suggest_refusal_maps_to_ai_invalid_response(
    recorder: Recorder, scripted
) -> None:
    scripted(triage_completion(None))  # refusal / no parsed payload
    with pytest.raises(adapter.AiInvalidResponse):
        await adapter.triage_suggest("desc", ["Network"])


@pytest.mark.asyncio
async def test_triage_suggest_schema_violation_maps_to_ai_invalid_response(
    recorder: Recorder, scripted
) -> None:
    from pydantic import ValidationError

    from app.schemas.triage import TriageSuggestionDraft

    with pytest.raises(ValidationError) as exc_info:
        TriageSuggestionDraft.model_validate({"category": []})
    scripted(exc_info.value)
    with pytest.raises(adapter.AiInvalidResponse):
        await adapter.triage_suggest("desc", ["Network"])
