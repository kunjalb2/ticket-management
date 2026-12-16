"""Triage service rule unit tests (feature 015 — T006, T018).

Covers: the insufficient-input gate (no AI call), active-category matching
(case/whitespace-insensitive), independent part-dropping, all-parts-dropped
reasons, degradation mapping (FR-007), and outcome classification for the
audit trail (research D6). The adapter seam is stubbed exactly like the
AI-assignment tests stub `recommend` — no live API call.
"""

import pytest
from unittest.mock import AsyncMock, Mock
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.category import Category
from app.models.ticket import TicketPriority
from app.schemas.triage import TriageSuggestionContext, TriageSuggestionDraft
from app.services import openai_client_adapter, triage_service
from tests.conftest import make_ticket  # noqa: F401 — fixture import


@pytest.fixture(autouse=True)
def ai_enabled(monkeypatch: pytest.MonkeyPatch):
    """The test rig ships OPENAI_API_KEY empty (feature 010) — these tests
    exercise the AI path, so enable it except where a test asserts the
    disabled behavior."""
    from app.core.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "openai_api_key", "test-key", raising=False)


def stub_triage(monkeypatch: pytest.MonkeyPatch, draft: TriageSuggestionDraft):
    calls: list[tuple[str, list[str]]] = []

    async def fake_triage_suggest(
        description: str, active_category_names: list[str]
    ) -> TriageSuggestionDraft:
        calls.append((description, active_category_names))
        return draft

    monkeypatch.setattr(openai_client_adapter, "triage_suggest", fake_triage_suggest)
    return calls


def stub_triage_error(monkeypatch: pytest.MonkeyPatch, error: Exception) -> None:
    async def failing_triage_suggest(
        description: str, active_category_names: list[str]
    ) -> TriageSuggestionDraft:
        raise error

    monkeypatch.setattr(
        openai_client_adapter, "triage_suggest", failing_triage_suggest
    )


def draft(**parts: object) -> TriageSuggestionDraft:
    return TriageSuggestionDraft.model_validate(parts)


async def add_category(db, name: str, is_active: bool = True) -> Category:
    category = Category(name=name, is_active=is_active)
    db.add(category)
    await db.flush()
    return category


LONG = "VPN drops every time I connect from home since this morning"

# --- Insufficient-input gate (US2-4, research D3) ---------------------------------


async def test_short_description_declined_before_any_ai_call(
    db, ticket_env, monkeypatch
) -> None:
    calls = stub_triage(monkeypatch, draft(category="Network"))
    result = await triage_service.suggest_triage(db, "  too short  ")
    assert result.status == "no_suggestion"
    assert result.reason == "insufficient_input"
    assert calls == []  # gate fires before the adapter


async def test_boundary_description_exactly_at_threshold_passes_gate(
    db, ticket_env, monkeypatch
) -> None:
    await add_category(db, "Network")
    calls = stub_triage(monkeypatch, draft(category="Network"))
    result = await triage_service.suggest_triage(db, "x" * 20)
    assert result.status == "suggestion"
    assert len(calls) == 1


# --- Misconfigured (FR-007, research D3) -------------------------------------------


async def test_empty_api_key_maps_to_misconfigured_without_call(
    db, ticket_env, monkeypatch
) -> None:
    from app.core.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "openai_api_key", "", raising=False)
    calls = stub_triage(monkeypatch, draft(category="Network"))
    result = await triage_service.suggest_triage(db, LONG)
    assert result.status == "no_suggestion"
    assert result.reason == "misconfigured"
    assert calls == []


# --- Active-category matching (FR-003, research D7) --------------------------------


async def test_category_matched_case_and_whitespace_insensitively(
    db, ticket_env, monkeypatch
) -> None:
    await add_category(db, "Wifi Trouble")
    calls = stub_triage(
        monkeypatch, draft(category="  wifi   trouble  ", priority="high")
    )
    result = await triage_service.suggest_triage(db, LONG)
    assert result.status == "suggestion"
    assert result.category is not None
    assert result.category.name == "Wifi Trouble"
    assert result.priority == TicketPriority.high
    # The model saw every active name as data (ticket_env's two + this one).
    assert sorted(calls[0][1]) == ["Access Request", "Infra Issue", "Wifi Trouble"]


async def test_category_matching_inactive_category_is_dropped(
    db, ticket_env, monkeypatch
) -> None:
    await add_category(db, "Legacy Thing", is_active=False)
    stub_triage(monkeypatch, draft(category="Legacy Thing"))
    result = await triage_service.suggest_triage(db, LONG)
    assert result.status == "no_suggestion"
    assert result.reason == "no_matching_category"


async def test_ticket_env_active_categories_are_passed_to_the_adapter(
    db, ticket_env, monkeypatch
) -> None:
    calls = stub_triage(monkeypatch, draft())
    await triage_service.suggest_triage(db, LONG)
    assert sorted(calls[0][1]) == sorted(
        [ticket_env.category_approval.name, ticket_env.category_open.name]
    )


# --- Independent part-dropping (FR-002, research D7) --------------------------------


async def test_unmatched_category_dropped_but_usable_parts_survive(
    db, ticket_env, monkeypatch
) -> None:
    await add_category(db, "Network")
    stub_triage(
        monkeypatch,
        draft(category="Nonexistent", priority="urgent", summary="VPN flaps"),
    )
    result = await triage_service.suggest_triage(db, LONG)
    assert result.status == "suggestion"
    assert result.category is None  # unmatched category dropped
    assert result.priority is None  # out-of-scale priority dropped
    assert result.summary == "VPN flaps"  # summary survives
    assert result.rationale is None


async def test_all_parts_dropped_with_proposed_category_maps_to_no_matching_category(
    db, ticket_env, monkeypatch
) -> None:
    stub_triage(monkeypatch, draft(category="Nope"))
    result = await triage_service.suggest_triage(db, LONG)
    assert result.status == "no_suggestion"
    assert result.reason == "no_matching_category"


async def test_entirely_empty_draft_maps_to_invalid_response(
    db, ticket_env, monkeypatch
) -> None:
    stub_triage(monkeypatch, draft())
    result = await triage_service.suggest_triage(db, LONG)
    assert result.status == "no_suggestion"
    assert result.reason == "invalid_response"


# --- Adapter error mapping (FR-007, research D3) ------------------------------------


async def test_ai_timeout_maps_to_timeout(db, ticket_env, monkeypatch) -> None:
    stub_triage_error(monkeypatch, openai_client_adapter.AiTimeout("late"))
    result = await triage_service.suggest_triage(db, LONG)
    assert result.status == "no_suggestion"
    assert result.reason == "timeout"


async def test_ai_unavailable_maps_to_unavailable(
    db, ticket_env, monkeypatch
) -> None:
    stub_triage_error(
        monkeypatch, openai_client_adapter.AiUnavailable("down")
    )
    result = await triage_service.suggest_triage(db, LONG)
    assert result.status == "no_suggestion"
    assert result.reason == "unavailable"


async def test_ai_invalid_response_maps_to_invalid_response(
    db, ticket_env, monkeypatch
) -> None:
    stub_triage_error(
        monkeypatch, openai_client_adapter.AiInvalidResponse("garbage")
    )
    result = await triage_service.suggest_triage(db, LONG)
    assert result.status == "no_suggestion"
    assert result.reason == "invalid_response"


# --- Outcome classification (US3, T018, research D6) ---------------------------------


def _outcome(applied: bool, suggested_category_id: int | None):
    from app.models.triage_suggestion_outcome import TriageSuggestionOutcome

    return TriageSuggestionOutcome(
        ticket_id=1,
        applied=applied,
        suggested_category_id=suggested_category_id,
    )


def test_classification_applied_when_same_category() -> None:
    ticket = Mock(category_id=3)
    assert triage_service.classify_outcome(_outcome(True, 3), ticket) == "applied"


def test_classification_overridden_when_category_changed() -> None:
    ticket = Mock(category_id=5)
    assert triage_service.classify_outcome(_outcome(True, 3), ticket) == "overridden"


def test_classification_overridden_when_no_suggested_category() -> None:
    ticket = Mock(category_id=5)
    assert (
        triage_service.classify_outcome(_outcome(True, None), ticket)
        == "overridden"
    )


def test_classification_unused_when_not_applied() -> None:
    ticket = Mock(category_id=3)
    assert triage_service.classify_outcome(_outcome(False, 3), ticket) == "unused"


# --- record_outcome never raises (FR-011, T018, research D5) --------------------------


async def test_record_outcome_survives_insert_failure() -> None:
    failing_db = AsyncMock(spec=AsyncSession)
    failing_db.add.side_effect = RuntimeError("insert exploded")
    ticket = Mock(id=42)

    # FR-011: recording failures never propagate — the ticket is unaffected.
    await triage_service.record_outcome(
        failing_db,
        ticket,
        TriageSuggestionContext(
            applied=True,
            category_id=3,
            category_name="Network",
            priority="high",
            summary="s",
            rationale="r",
        ),
    )
