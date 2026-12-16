"""Integration tests — triage suggestion endpoints (feature 015, T007/T015/T019/T027).

No live OpenAI call: the adapter seam is stubbed to return a canned draft
(research D9). Covers the suggest endpoint (US1/US2), outcome recording on
creation (US3), and the leader-scoped insights endpoint (US4).
"""

from typing import Any

import pytest
from sqlalchemy import select

from app.models.category import Category
from app.models.ticket import TicketPriority
from app.services import openai_client_adapter, triage_service
from app.schemas.triage import TriageSuggestionDraft
from tests.conftest import login_as  # noqa: F401 — fixture import

LONG = "VPN drops every time I connect from home since this morning; cannot reach internal tools."


def stub_triage(monkeypatch: pytest.MonkeyPatch, draft: TriageSuggestionDraft):
    async def fake_triage_suggest(
        description: str, active_category_names: list[str]
    ) -> TriageSuggestionDraft:
        return draft

    monkeypatch.setattr(openai_client_adapter, "triage_suggest", fake_triage_suggest)


def enable_ai(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "openai_api_key", "integration-key", raising=False)


async def request_suggestion(client, description: str = LONG) -> Any:
    return await client.post(
        "/api/tickets/triage-suggestion", json={"description": description}
    )


# --- US1: suggest endpoint (T007) -----------------------------------------------------


async def test_suggest_happy_path_resolves_category_server_side(
    client, db, ticket_env, monkeypatch
) -> None:
    enable_ai(monkeypatch)
    stub_triage(monkeypatch, TriageSuggestionDraft(category="infra issue", priority="high", summary="VPN flaps"))
    await login_as(client, db, ticket_env.requester)

    res = await request_suggestion(client)

    assert res.status_code == 200, res.text
    body = res.json()
    assert body["status"] == "suggestion"
    # Category resolved against the ACTIVE list, never echoed as raw text.
    assert body["category"] == {
        "id": ticket_env.category_open.id,
        "name": ticket_env.category_open.name,
    }
    assert body["priority"] == "high"
    assert body["summary"] == "VPN flaps"


async def test_suggest_requires_authentication(client, db) -> None:
    res = await request_suggestion(client)
    assert res.status_code == 401


async def test_suggest_blank_description_is_422_not_ai_failure(
    client, db, ticket_env, monkeypatch
) -> None:
    enable_ai(monkeypatch)
    called = False

    async def fake_triage_suggest(
        description: str, active_category_names: list[str]
    ) -> TriageSuggestionDraft:
        nonlocal called
        called = True
        return TriageSuggestionDraft()

    monkeypatch.setattr(openai_client_adapter, "triage_suggest", fake_triage_suggest)
    await login_as(client, db, ticket_env.requester)

    res = await client.post(
        "/api/tickets/triage-suggestion", json={"description": "   "}
    )
    assert res.status_code == 422  # input-shape validation, not an AI outcome
    assert not called  # declined before any AI call


# --- US2: every degradation is a 200 typed outcome (T015) ------------------------------


async def _suggestion_outcome(client, db, ticket_env, monkeypatch) -> dict:
    await login_as(client, db, ticket_env.requester)
    res = await request_suggestion(client)
    assert res.status_code == 200, res.text
    return res.json()


async def test_unconfigured_provider_yields_misconfigured_outcome(
    client, db, ticket_env, monkeypatch
) -> None:
    from app.core.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "openai_api_key", "", raising=False)
    body = await _suggestion_outcome(client, db, ticket_env, monkeypatch)
    assert body == {"status": "no_suggestion", "reason": "misconfigured"}


async def test_adapter_unavailable_yields_unavailable_outcome(
    client, db, ticket_env, monkeypatch
) -> None:
    enable_ai(monkeypatch)

    async def failing(description: str, names: list[str]) -> TriageSuggestionDraft:
        raise openai_client_adapter.AiUnavailable("provider down")

    monkeypatch.setattr(openai_client_adapter, "triage_suggest", failing)
    body = await _suggestion_outcome(client, db, ticket_env, monkeypatch)
    assert body == {"status": "no_suggestion", "reason": "unavailable"}
    # SC-004: ticket creation unaffected — same form flow still works. The
    # AI-enabled create enqueues the background assignment task, so keep it
    # offline and on the test session (no live call, no dev-DB access).
    from app.services import ai_assignment_service

    from app.schemas.ai_recommendation import RecommendationResponse

    async def fake_recommend(
        category_name: str, description: str, candidates: list
    ) -> RecommendationResponse:
        return RecommendationResponse.model_validate(
            {
                "recommended_member_id": 0,
                "confidence": 0.5,
                "reasoning": "stubbed",
                "ranked_alternatives": [],
            }
        )

    monkeypatch.setattr(openai_client_adapter, "recommend", fake_recommend)

    class SessionCtx:
        def __init__(self, session) -> None:
            self._session = session

        async def __aenter__(self):
            return self._session

        async def __aexit__(self, *exc):
            return None

    class FactoryStub:
        def __init__(self, session) -> None:
            self._session = session

        def __call__(self) -> SessionCtx:
            return SessionCtx(self._session)

    monkeypatch.setattr(
        ai_assignment_service, "_factory", FactoryStub(db)
    )
    created = await client.post(
        "/api/tickets",
        json={
            "category_id": ticket_env.category_open.id,
            "description": LONG,
            "priority": "medium",
        },
    )
    assert created.status_code == 201, created.text


async def test_adapter_timeout_yields_timeout_outcome(
    client, db, ticket_env, monkeypatch
) -> None:
    enable_ai(monkeypatch)

    async def failing(description: str, names: list[str]) -> TriageSuggestionDraft:
        raise openai_client_adapter.AiTimeout("late")

    monkeypatch.setattr(openai_client_adapter, "triage_suggest", failing)
    body = await _suggestion_outcome(client, db, ticket_env, monkeypatch)
    assert body == {"status": "no_suggestion", "reason": "timeout"}


async def test_garbage_draft_yields_invalid_response_outcome(
    client, db, ticket_env, monkeypatch
) -> None:
    enable_ai(monkeypatch)
    stub_triage(monkeypatch, TriageSuggestionDraft())
    body = await _suggestion_outcome(client, db, ticket_env, monkeypatch)
    assert body == {"status": "no_suggestion", "reason": "invalid_response"}


async def test_unmatched_category_yields_no_matching_category_outcome(
    client, db, ticket_env, monkeypatch
) -> None:
    enable_ai(monkeypatch)
    stub_triage(monkeypatch, TriageSuggestionDraft(category="Invented Thing"))
    body = await _suggestion_outcome(client, db, ticket_env, monkeypatch)
    assert body == {"status": "no_suggestion", "reason": "no_matching_category"}


async def test_short_description_yields_insufficient_input_outcome(
    client, db, ticket_env, monkeypatch
) -> None:
    enable_ai(monkeypatch)
    called = False

    async def fake(description: str, names: list[str]) -> TriageSuggestionDraft:
        nonlocal called
        called = True
        return TriageSuggestionDraft()

    monkeypatch.setattr(openai_client_adapter, "triage_suggest", fake)
    await login_as(client, db, ticket_env.requester)
    res = await client.post(
        "/api/tickets/triage-suggestion", json={"description": "short"}
    )
    assert res.status_code == 200
    assert res.json() == {"status": "no_suggestion", "reason": "insufficient_input"}
    assert not called  # declined before any AI call


# --- US3: outcome recording on creation (T019, research D5/D6) ------------------------

from app.models.triage_suggestion_outcome import TriageSuggestionOutcome  # noqa: E402


async def _outcomes(db) -> list:
    result = await db.execute(select(TriageSuggestionOutcome))
    return list(result.scalars().all())


async def test_applied_suggestion_records_row_with_recommendation_and_final_values(
    client, db, ticket_env
) -> None:
    await login_as(client, db, ticket_env.requester)
    res = await client.post(
        "/api/tickets",
        json={
            "category_id": ticket_env.category_open.id,
            "description": LONG,
            "priority": "high",
            "triage_suggestion": {
                "applied": True,
                "category_id": ticket_env.category_open.id,
                "category_name": ticket_env.category_open.name,
                "priority": "high",
                "summary": "VPN flaps",
                "rationale": "blocking work",
            },
        },
    )
    assert res.status_code == 201, res.text
    rows = await _outcomes(db)
    assert len(rows) == 1
    row = rows[0]
    # Original recommendation...
    assert row.applied is True
    assert row.suggested_category_id == ticket_env.category_open.id
    assert row.suggested_category_name == ticket_env.category_open.name
    assert row.suggested_priority is TicketPriority.high
    assert row.suggested_summary == "VPN flaps"
    assert row.suggested_rationale == "blocking work"
    # ...and final submitted values read from the ticket.
    assert row.ticket.category_id == ticket_env.category_open.id
    assert row.ticket.priority is TicketPriority.high


async def test_applied_then_changed_category_records_override(
    client, db, ticket_env
) -> None:
    """Principle VII gate: the override is auditable — recommendation and
    human outcome side by side on the immutable row."""
    await login_as(client, db, ticket_env.requester)
    res = await client.post(
        "/api/tickets",
        json={
            "category_id": ticket_env.category_approval.id,
            "description": LONG,
            "priority": "medium",
            "triage_suggestion": {
                "applied": True,
                "category_id": ticket_env.category_open.id,
                "category_name": ticket_env.category_open.name,
                "priority": "high",
            },
        },
    )
    assert res.status_code == 201, res.text
    rows = await _outcomes(db)
    assert len(rows) == 1
    row = rows[0]
    assert row.applied is True
    assert row.suggested_category_id == ticket_env.category_open.id
    assert row.ticket.category_id == ticket_env.category_approval.id
    # Classification: applied + different final category → overridden.
    assert triage_service.classify_outcome(row, row.ticket) == "overridden"


async def test_shown_but_not_applied_records_unused_row(
    client, db, ticket_env
) -> None:
    await login_as(client, db, ticket_env.requester)
    res = await client.post(
        "/api/tickets",
        json={
            "category_id": ticket_env.category_open.id,
            "description": LONG,
            "priority": "low",
            "triage_suggestion": {"applied": False},
        },
    )
    assert res.status_code == 201, res.text
    rows = await _outcomes(db)
    assert len(rows) == 1
    row = rows[0]
    assert row.applied is False
    assert triage_service.classify_outcome(row, row.ticket) == "unused"


async def test_omitted_context_writes_no_row(client, db, ticket_env) -> None:
    """US3-3 / FR-006: dismissed or never-requested strips leave no trace."""
    await login_as(client, db, ticket_env.requester)
    res = await client.post(
        "/api/tickets",
        json={
            "category_id": ticket_env.category_open.id,
            "description": LONG,
            "priority": "medium",
        },
    )
    assert res.status_code == 201, res.text
    assert await _outcomes(db) == []


async def test_outcome_write_failure_still_creates_ticket(
    client, db, ticket_env, monkeypatch
) -> None:
    """FR-011: a simulated outcome-write failure must not affect the 201."""

    def exploding_outcome(*args: object, **kwargs: object) -> object:
        raise RuntimeError("simulated outcome-write failure")

    monkeypatch.setattr(
        triage_service, "TriageSuggestionOutcome", exploding_outcome
    )
    await login_as(client, db, ticket_env.requester)
    res = await client.post(
        "/api/tickets",
        json={
            "category_id": ticket_env.category_open.id,
            "description": LONG,
            "priority": "medium",
            "triage_suggestion": {
                "applied": True,
                "category_id": ticket_env.category_open.id,
                "category_name": ticket_env.category_open.name,
                "priority": "high",
            },
        },
    )
    assert res.status_code == 201, res.text
    # The ticket row exists despite the outcome failure.
    from app.models.ticket import Ticket

    tickets = (
        (await db.execute(select(Ticket).where(Ticket.id == res.json()["id"])))
        .scalars()
        .all()
    )
    assert len(tickets) == 1


# --- US4: leader-scoped insights (T027, research D8) ----------------------------------


async def _create_with_outcome(
    client, category_id: int, context: dict | None
) -> None:
    body: dict = {
        "category_id": category_id,
        "description": LONG,
        "priority": "medium",
    }
    if context is not None:
        body["triage_suggestion"] = context
    res = await client.post("/api/tickets", json=body)
    assert res.status_code == 201, res.text


async def _insights(client) -> Any:
    res = await client.get("/api/tickets/triage-insights")
    assert res.status_code == 200, res.text
    return res.json()


async def test_leader_sees_scoped_counts_and_override_pairs(
    client, db, ticket_env, monkeypatch
) -> None:
    """US4-1/US4-2 / SC-005: applied/overridden/unused counts plus the
    most-frequent category override pairs, sorted by count desc."""
    open_id = ticket_env.category_open.id
    approval_id = ticket_env.category_approval.id
    await login_as(client, db, ticket_env.requester)
    # (a) applied unchanged
    await _create_with_outcome(
        client,
        open_id,
        {"applied": True, "category_id": open_id, "category_name": ticket_env.category_open.name},
    )
    # (b) overridden: suggested Infra → submitted Access
    await _create_with_outcome(
        client,
        approval_id,
        {"applied": True, "category_id": open_id, "category_name": ticket_env.category_open.name},
    )
    # (c) same override again → the pair should count twice
    await _create_with_outcome(
        client,
        approval_id,
        {"applied": True, "category_id": open_id, "category_name": ticket_env.category_open.name},
    )
    # (d) shown but ignored → unused
    await _create_with_outcome(client, open_id, {"applied": False})

    await login_as(client, db, ticket_env.other_leader)
    data = await _insights(client)
    assert data["total"] == 4
    assert data["applied"] == 1
    assert data["overridden"] == 2
    assert data["unused"] == 1
    assert data["category_overrides"] == [
        {
            "from_category_id": open_id,
            "from_category_name": ticket_env.category_open.name,
            "to_category_id": approval_id,
            "to_category_name": ticket_env.category_approval.name,
            "count": 2,
        }
    ]

    # Support Leader and Super Admin see ALL outcomes — including one raised
    # by a Support member outside the Operations leader's scope.
    await login_as(client, db, ticket_env.member_a)
    await _create_with_outcome(
        client,
        open_id,
        {"applied": True, "category_id": open_id, "category_name": ticket_env.category_open.name},
    )
    await login_as(client, db, ticket_env.leader)
    data = await _insights(client)
    assert data["total"] == 5
    assert data["applied"] == 2

    await login_as(client, db, ticket_env.admin)
    data = await _insights(client)
    assert data["total"] == 5


async def test_regular_leader_scope_excludes_other_teams(
    client, db, ticket_env, monkeypatch
) -> None:
    """Scope isolation (research D8): a regular Team Leader's counts cover
    only tickets raised/assigned within their led teams' member scope."""
    open_id = ticket_env.category_open.id
    await login_as(client, db, ticket_env.member_a)  # Support member
    await _create_with_outcome(
        client,
        open_id,
        {"applied": True, "category_id": open_id, "category_name": ticket_env.category_open.name},
    )
    await login_as(client, db, ticket_env.other_leader)  # Operations leader
    data = await _insights(client)
    assert data["total"] == 0


async def test_team_member_gets_403_on_insights(
    client, db, ticket_env
) -> None:
    """FR-010 / US4-3: plain Team Members cannot see suggestion data."""
    await login_as(client, db, ticket_env.member_a)
    res = await client.get("/api/tickets/triage-insights")
    assert res.status_code == 403
