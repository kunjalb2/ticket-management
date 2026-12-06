"""FR-016/FR-017 visibility tests (feature 004, research D6).

`detail` is serialized only to super_admin and the Support Team Leader;
Team Members and Support members receive `detail: null` — server-side
filtering at the API layer, never client-side hiding (contracts/api.md).
"""

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.services import ai_assignment_service
from app.services import openai_client_adapter
from tests.conftest import login_as  # noqa: F401 — fixture import


class FactoryStub:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def __call__(self) -> Any:
        session = self._session

        class _Ctx:
            async def __aenter__(self) -> AsyncSession:
                return session

            async def __aexit__(self, *exc: object) -> None:
                return None

        return _Ctx()


async def setup_ticket_with_ai_entries(
    client, db: AsyncSession, ticket_env, monkeypatch, mode: str
) -> int:
    """Create an AI-assigned (`mode="assigned"`) or AI-fallback
    (`mode="fallback"`) ticket with a stubbed adapter; returns ticket id."""
    settings = get_settings()
    monkeypatch.setattr(settings, "openai_api_key", "vis-key", raising=False)
    monkeypatch.setattr(
        ai_assignment_service, "_factory", lambda: FactoryStub(db)
    )

    from app.models.skill_profile import SkillProfile

    db.add(
        SkillProfile(
            user_id=ticket_env.member_b.id,
            skills=["mysql", "performance"],
            years_experience=6,
            bio="Database specialist.",
        )
    )
    await db.flush()

    if mode == "assigned":
        from app.schemas.ai_recommendation import RecommendationResponse

        async def fake_recommend(category_name: str, description: str, candidates) -> RecommendationResponse:
            return RecommendationResponse.model_validate(
                {
                    "recommended_member_id": ticket_env.member_b.id,
                    "confidence": 0.9,
                    "reasoning": "Database depth.",
                    "ranked_alternatives": [],
                }
            )

        monkeypatch.setattr(
            openai_client_adapter, "recommend", fake_recommend
        )
    else:

        async def failing_recommend(category_name: str, description: str, candidates) -> None:
            raise openai_client_adapter.AiUnavailable("down")

        monkeypatch.setattr(
            openai_client_adapter, "recommend", failing_recommend
        )

    await login_as(client, db, ticket_env.requester)
    res = await client.post(
        "/api/tickets",
        json={
            "category_id": ticket_env.category_open.id,
            "description": "MySQL performance troubleshooting needed.",
            "priority": "high",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()["id"]


async def history_detail_for(client, db, ticket_env, user, ticket_id: int) -> Any:
    await login_as(client, db, user)
    res = await client.get(f"/api/tickets/{ticket_id}/history")
    assert res.status_code == 200
    entries = res.json()
    matches = [
        e
        for e in entries
        if e["event_type"] in ("ai_assigned", "ai_fallback")
    ]
    assert len(matches) == 1
    return matches[0]["detail"]


async def test_privileged_viewers_get_full_detail(
    client, db, ticket_env, monkeypatch
) -> None:
    ticket_id = await setup_ticket_with_ai_entries(
        client, db, ticket_env, monkeypatch, mode="assigned"
    )
    for viewer in (ticket_env.admin, ticket_env.leader):
        detail = await history_detail_for(
            client, db, ticket_env, viewer, ticket_id
        )
        assert detail is not None
        assert detail["model"] == "gpt-4.1-mini"
        assert detail["recommended_member_id"] == ticket_env.member_b.id
        assert detail["confidence"] == 0.9
        assert detail["reasoning"] == "Database depth."
        assert detail["inputs_summary"]["profiles_provided"] == 1


async def test_unprivileged_viewers_get_null_detail(
    client, db, ticket_env, monkeypatch
) -> None:
    ticket_id = await setup_ticket_with_ai_entries(
        client, db, ticket_env, monkeypatch, mode="assigned"
    )
    # The plain requester (creator) and the assigned Support member both
    # see the event itself, but never the recommendation payload (FR-017).
    for viewer in (ticket_env.requester, ticket_env.member_b):
        detail = await history_detail_for(
            client, db, ticket_env, viewer, ticket_id
        )
        assert detail is None


async def test_fallback_entries_follow_the_same_rule(
    client, db, ticket_env, monkeypatch
) -> None:
    ticket_id = await setup_ticket_with_ai_entries(
        client, db, ticket_env, monkeypatch, mode="fallback"
    )
    admin_detail = await history_detail_for(
        client, db, ticket_env, ticket_env.admin, ticket_id
    )
    assert admin_detail is not None
    assert admin_detail["reason"] == "unavailable"

    # The ticket is unassigned in the fallback scenario, so the unprivileged
    # viewer here is its creator (FR-017).
    member_detail = await history_detail_for(
        client, db, ticket_env, ticket_env.requester, ticket_id
    )
    assert member_detail is None


async def test_other_team_leader_cannot_even_see_the_ticket(
    client, db, ticket_env, monkeypatch
) -> None:
    """A leader of a non-Support team is not *the* Support Team Leader —
    the 003 visibility rule already excludes them from the ticket, so the
    `detail` question never even arises."""
    ticket_id = await setup_ticket_with_ai_entries(
        client, db, ticket_env, monkeypatch, mode="assigned"
    )
    await login_as(client, db, ticket_env.other_leader)
    res = await client.get(f"/api/tickets/{ticket_id}/history")
    assert res.status_code == 403
