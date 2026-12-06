"""Integration tests — SC-001 journey with a stubbed adapter (feature 004).

No live OpenAI call: the adapter seam is stubbed to return a canned
recommendation (research D9). The background task's session factory is
rebound to the per-test rolled-back session.
"""

from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.skill_profile import SkillProfile
from app.models.ticket_history import TicketHistory
from app.services import ai_assignment_service
from app.services import openai_client_adapter
from tests.conftest import login_as  # noqa: F401 — fixture import


class SessionCtx:
    """Async context manager yielding the existing per-test session."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def __aenter__(self) -> AsyncSession:
        return self._session

    async def __aexit__(self, *exc: object) -> None:
        return None


class FactoryStub:
    """Stands in for `async_sessionmaker`: yields the existing per-test
    session instead of opening a new engine one."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def __call__(self) -> SessionCtx:
        return SessionCtx(self._session)


async def give_profile(db: AsyncSession, user_id: int, skills: list[str]) -> None:
    db.add(
        SkillProfile(
            user_id=user_id,
            skills=skills,
            years_experience=4,
            bio=f"Skilled in {', '.join(skills)}.",
        )
    )
    await db.flush()


def stub_recommendation(monkeypatch, member_id: int) -> None:
    from app.schemas.ai_recommendation import RecommendationResponse

    async def fake_recommend(
        category_name: str,
        description: str,
        candidates: list,
    ) -> RecommendationResponse:
        return RecommendationResponse.model_validate(
            {
                "recommended_member_id": member_id,
                "confidence": 0.87,
                "reasoning": "Sam's profile lists MySQL and performance "
                "troubleshooting, matching the ticket's slow-query complaint.",
                "ranked_alternatives": [
                    {
                        "member_id": candidates[-1].member_id,
                        "confidence": 0.41,
                        "reason": "General backend skills.",
                    }
                ],
            }
        )

    monkeypatch.setattr(openai_client_adapter, "recommend", fake_recommend)


def enable_ai(monkeypatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "openai_api_key", "integration-key", raising=False)


async def create_matching_ticket(client, ticket_env) -> dict:
    res = await client.post(
        "/api/tickets",
        json={
            "category_id": ticket_env.category_open.id,
            "description": "Production MySQL queries time out after the "
            "deploy; need performance troubleshooting.",
            "priority": "high",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


async def test_sc001_no_approval_ticket_auto_assigns(
    client, db, ticket_env, monkeypatch
) -> None:
    enable_ai(monkeypatch)
    monkeypatch.setattr(
        ai_assignment_service, "_factory", lambda: FactoryStub(db)
    )
    await give_profile(db, ticket_env.member_a.id, ["ui", "css"])
    await give_profile(
        db, ticket_env.member_b.id, ["mysql", "performance"]
    )
    stub_recommendation(monkeypatch, ticket_env.member_b.id)
    await login_as(client, db, ticket_env.requester)

    body = await create_matching_ticket(client, ticket_env)

    # The create response itself is unaffected by the AI flow (FR-015).
    assert body["status"] == "open"
    assert body["assigned_to"] is None

    # The background task has completed by the time the response returns.
    detail_res = await client.get(f"/api/tickets/{body['id']}")
    assert detail_res.status_code == 200
    assert detail_res.json()["assigned_to"]["id"] == ticket_env.member_b.id

    # History records the recommendation (leader = privileged viewer).
    await login_as(client, db, ticket_env.leader)
    history_res = await client.get(f"/api/tickets/{body['id']}/history")
    assert history_res.status_code == 200
    entries = history_res.json()
    ai_entries = [
        e for e in entries if e["event_type"] == "ai_assigned"
    ]
    assert len(ai_entries) == 1
    entry = ai_entries[0]
    assert entry["actor"] is None
    assert entry["new_assignee"]["id"] == ticket_env.member_b.id
    detail = entry["detail"]
    assert detail is not None
    assert detail["model"] == "gpt-4.1-mini"
    assert detail["recommended_member_id"] == ticket_env.member_b.id
    assert detail["confidence"] == 0.87
    assert "MySQL" in detail["reasoning"]
    assert len(detail["ranked_alternatives"]) == 1
    assert detail["inputs_summary"]["category_name"] == "Infra Issue"
    assert detail["inputs_summary"]["profiles_provided"] == 2
    assert "MySQL" in detail["inputs_summary"]["description_excerpt"]


async def test_sc001_approval_route_auto_assigns_after_approve(
    client, db, ticket_env, monkeypatch
) -> None:
    enable_ai(monkeypatch)
    monkeypatch.setattr(
        ai_assignment_service, "_factory", lambda: FactoryStub(db)
    )
    await give_profile(
        db, ticket_env.member_a.id, ["mysql", "performance"]
    )
    await give_profile(db, ticket_env.member_b.id, ["ui", "css"])
    stub_recommendation(monkeypatch, ticket_env.member_a.id)

    await login_as(client, db, ticket_env.requester)
    res = await client.post(
        "/api/tickets",
        json={
            "category_id": ticket_env.category_approval.id,
            "description": "MySQL performance troubleshooting needed.",
            "priority": "medium",
        },
    )
    assert res.status_code == 201, res.text
    ticket_id = res.json()["id"]
    assert res.json()["status"] == "pending_approval"
    assert res.json()["assigned_to"] is None

    # Designated approver approves → ticket goes open → AI assigns.
    await login_as(client, db, ticket_env.leader)
    approve_res = await client.post(f"/api/tickets/{ticket_id}/approve")
    assert approve_res.status_code == 200, approve_res.text
    assert approve_res.json()["assigned_to"] is None  # off the request path

    detail_res = await client.get(f"/api/tickets/{ticket_id}")
    assert detail_res.json()["assigned_to"]["id"] == ticket_env.member_a.id

    history_res = await client.get(f"/api/tickets/{ticket_id}/history")
    event_types = [e["event_type"] for e in history_res.json()]
    assert event_types == ["created", "approved", "ai_assigned"]


async def test_no_enqueued_task_without_api_key(
    client, db, ticket_env, monkeypatch
) -> None:
    """research D8: empty key → no AI task at all; 003 behavior unchanged."""
    settings = get_settings()
    monkeypatch.setattr(settings, "openai_api_key", "", raising=False)
    await login_as(client, db, ticket_env.requester)

    body = await create_matching_ticket(client, ticket_env)
    entries = (
        (
            await db.execute(
                select(TicketHistory).where(
                    TicketHistory.ticket_id == body["id"]
                )
            )
        )
        .scalars()
        .all()
    )
    assert [e.event_type.value for e in entries] == ["created"]


# --- SC-003 / SC-006: AI failure degrades to the manual flow ------------------


async def stub_recommend_error(monkeypatch, error: Exception) -> None:
    async def fake_recommend(category_name: str, description: str, candidates) -> None:
        raise error

    monkeypatch.setattr(openai_client_adapter, "recommend", fake_recommend)


async def give_profiles(db: AsyncSession, ticket_env) -> None:
    await give_profile(db, ticket_env.member_a.id, ["ui", "css"])
    await give_profile(
        db, ticket_env.member_b.id, ["mysql", "performance"]
    )


async def history_via_api(client, db, ticket_env, ticket_id: int) -> list:
    await login_as(client, db, ticket_env.admin)
    res = await client.get(f"/api/tickets/{ticket_id}/history")
    assert res.status_code == 200
    return res.json()


@pytest.mark.parametrize(
    ("error", "expected_reason"),
    [
        (openai_client_adapter.AiUnavailable("down"), "unavailable"),
        (openai_client_adapter.AiTimeout("slow"), "timeout"),
        (
            openai_client_adapter.AiInvalidResponse("garbage"),
            "invalid_response",
        ),
    ],
)
async def test_sc003_ai_failure_leaves_ticket_manually_assignable(
    client, db, ticket_env, monkeypatch, error, expected_reason
) -> None:
    enable_ai(monkeypatch)
    monkeypatch.setattr(
        ai_assignment_service, "_factory", lambda: FactoryStub(db)
    )
    await give_profiles(db, ticket_env)
    await stub_recommend_error(monkeypatch, error)
    await login_as(client, db, ticket_env.requester)

    body = await create_matching_ticket(client, ticket_env)

    # Creator's response is a normal success — no 4xx/5xx (FR-015).
    assert body["status"] == "open"
    assert body["assigned_to"] is None

    detail_res = await client.get(f"/api/tickets/{body['id']}")
    assert detail_res.status_code == 200
    assert detail_res.json()["assigned_to"] is None

    # The ticket is still assignable via the 003 endpoint (SC-006).
    await login_as(client, db, ticket_env.admin)
    assign_res = await client.post(
        f"/api/tickets/{body['id']}/assign",
        json={"assignee_id": ticket_env.member_b.id},
    )
    assert assign_res.status_code == 200, assign_res.text
    assert assign_res.json()["assigned_to"]["id"] == ticket_env.member_b.id

    # History shows creation + ai_fallback with the right reason.
    entries = await history_via_api(client, db, ticket_env, body["id"])
    fallback = [e for e in entries if e["event_type"] == "ai_fallback"]
    assert len(fallback) == 1
    assert fallback[0]["detail"]["reason"] == expected_reason
    assert fallback[0]["detail"]["model"] == "gpt-4.1-mini"
    assert fallback[0]["actor"] is None


async def test_sc003_ineligible_recommendation_falls_back(
    client, db, ticket_env, monkeypatch
) -> None:
    """FR-004: recommendation naming a non-Support member → fallback."""
    enable_ai(monkeypatch)
    monkeypatch.setattr(
        ai_assignment_service, "_factory", lambda: FactoryStub(db)
    )
    await give_profiles(db, ticket_env)
    stub_recommendation(monkeypatch, ticket_env.requester.id)
    await login_as(client, db, ticket_env.requester)

    body = await create_matching_ticket(client, ticket_env)

    assert body["status"] == "open"
    entries = await history_via_api(client, db, ticket_env, body["id"])
    fallback = [e for e in entries if e["event_type"] == "ai_fallback"]
    assert len(fallback) == 1
    assert fallback[0]["detail"]["reason"] == "candidate_not_eligible"

    detail_res = await client.get(f"/api/tickets/{body['id']}")
    assert detail_res.json()["assigned_to"] is None
