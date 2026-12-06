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
