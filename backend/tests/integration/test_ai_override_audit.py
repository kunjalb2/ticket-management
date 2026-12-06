"""Principle VII override-auditability tests (feature 004, FR-009/010/011).

The constitution's extra AI-feature requirement, end to end: an AI-assigned
ticket is overridden by a human through the existing 003 endpoint, and the
history shows BOTH the original recommendation (untouched, with detail) and
the override (`reassigned`, actor + previous/new assignee). Immutability is
structural — the test additionally documents that no API mutates either
entry (FR-011).
"""

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.skill_profile import SkillProfile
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


def enable_ai(monkeypatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(
        settings, "openai_api_key", "audit-key", raising=False
    )


async def setup_ai_assigned_ticket(
    client, db: AsyncSession, ticket_env, monkeypatch, assignee: object
) -> int:
    """Create + AI-assign a ticket; returns the ticket id."""
    enable_ai(monkeypatch)
    monkeypatch.setattr(
        ai_assignment_service, "_factory", lambda: FactoryStub(db)
    )
    db.add(
        SkillProfile(
            user_id=assignee.id,
            skills=["mysql", "performance"],
            years_experience=6,
            bio="Database specialist.",
        )
    )
    db.add(
        SkillProfile(
            user_id=ticket_env.member_a.id,
            skills=["ui", "css"],
            years_experience=2,
            bio="Frontend developer.",
        )
    )
    await db.flush()

    from app.schemas.ai_recommendation import RecommendationResponse

    async def fake_recommend(category_name: str, description: str, candidates) -> RecommendationResponse:
        return RecommendationResponse.model_validate(
            {
                "recommended_member_id": assignee.id,
                "confidence": 0.9,
                "reasoning": "Database depth.",
                "ranked_alternatives": [],
            }
        )

    monkeypatch.setattr(openai_client_adapter, "recommend", fake_recommend)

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
    ticket_id = res.json()["id"]
    detail = await client.get(f"/api/tickets/{ticket_id}")
    assert detail.json()["assigned_to"]["id"] == assignee.id
    return ticket_id


async def override(client, db, ticket_env, ticket_id: int, actor, new_assignee) -> None:
    await login_as(client, db, actor)
    res = await client.post(
        f"/api/tickets/{ticket_id}/assign",
        json={"assignee_id": new_assignee.id},
    )
    assert res.status_code == 200, res.text


async def fetch_history(client, ticket_id: int) -> list[dict]:
    res = await client.get(f"/api/tickets/{ticket_id}/history")
    assert res.status_code == 200
    return res.json()


async def test_leader_override_is_fully_audited(
    client, db, ticket_env, monkeypatch
) -> None:
    ticket_id = await setup_ai_assigned_ticket(
        client, db, ticket_env, monkeypatch, assignee=ticket_env.member_b
    )

    # The override: existing 003 endpoint, Support Team Leader as actor.
    await override(
        client, db, ticket_env, ticket_id, ticket_env.leader, ticket_env.member_a
    )

    entries = await fetch_history(client, ticket_id)
    types = [e["event_type"] for e in entries]
    assert types == ["created", "ai_assigned", "reassigned"]

    ai_entry = entries[1]
    # The original recommendation is untouched and complete (FR-010).
    assert ai_entry["actor"] is None
    assert ai_entry["new_assignee"]["id"] == ticket_env.member_b.id
    assert ai_entry["detail"]["model"] == "gpt-4.1-mini"
    assert ai_entry["detail"]["confidence"] == 0.9
    assert ai_entry["detail"]["reasoning"] == "Database depth."
    assert (
        ai_entry["detail"]["recommended_member_id"] == ticket_env.member_b.id
    )

    override_entry = entries[2]
    # The override carries the human actor and both assignees (FR-010).
    assert override_entry["actor"]["id"] == ticket_env.leader.id
    assert (
        override_entry["previous_assignee"]["id"] == ticket_env.member_b.id
    )
    assert override_entry["new_assignee"]["id"] == ticket_env.member_a.id
    assert override_entry["detail"] is None  # human entries carry no AI detail


async def test_super_admin_override_behaves_identically(
    client, db, ticket_env, monkeypatch
) -> None:
    ticket_id = await setup_ai_assigned_ticket(
        client, db, ticket_env, monkeypatch, assignee=ticket_env.member_b
    )

    await override(
        client, db, ticket_env, ticket_id, ticket_env.admin, ticket_env.member_a
    )

    entries = await fetch_history(client, ticket_id)
    types = [e["event_type"] for e in entries]
    assert types == ["created", "ai_assigned", "reassigned"]
    assert entries[1]["detail"] is not None
    assert entries[2]["actor"]["id"] == ticket_env.admin.id
    assert (
        entries[2]["previous_assignee"]["id"] == ticket_env.member_b.id
    )
    assert entries[2]["new_assignee"]["id"] == ticket_env.member_a.id


async def test_plain_team_member_cannot_override(
    client, db, ticket_env, monkeypatch
) -> None:
    """FR-009: only a Super Admin or the Support Team Leader may override."""
    ticket_id = await setup_ai_assigned_ticket(
        client, db, ticket_env, monkeypatch, assignee=ticket_env.member_b
    )

    await login_as(client, db, ticket_env.requester)
    res = await client.post(
        f"/api/tickets/{ticket_id}/assign",
        json={"assignee_id": ticket_env.member_a.id},
    )
    assert res.status_code == 403

    # Nothing changed: still assigned to the AI's pick, no extra entry.
    detail = await client.get(f"/api/tickets/{ticket_id}")
    assert detail.json()["assigned_to"]["id"] == ticket_env.member_b.id
    entries = await fetch_history(client, ticket_id)
    assert [e["event_type"] for e in entries] == ["created", "ai_assigned"]


async def test_no_api_mutates_history_entries(
    client, db, ticket_env, monkeypatch
) -> None:
    """FR-011: the audit trail has no update/delete path through the API —
    both the AI entry and the override survive a re-read byte-identical after
    further ticket activity (immutability is structural; this documents it)."""
    ticket_id = await setup_ai_assigned_ticket(
        client, db, ticket_env, monkeypatch, assignee=ticket_env.member_b
    )
    await override(
        client, db, ticket_env, ticket_id, ticket_env.leader, ticket_env.member_a
    )
    before = await fetch_history(client, ticket_id)

    # More activity on the ticket: the assigned member advances the status.
    await login_as(client, db, ticket_env.member_a)
    res = await client.post(
        f"/api/tickets/{ticket_id}/status",
        json={"to_status": "in_progress"},
    )
    assert res.status_code == 200, res.text

    # Re-read as a privileged viewer so `detail` visibility is identical
    # between the two snapshots (FR-016/FR-017 filtering, not mutation).
    await login_as(client, db, ticket_env.admin)
    after = await fetch_history(client, ticket_id)
    # The two earlier entries are unchanged, in order, with the same detail.
    assert [e["event_type"] for e in after] == [
        "created",
        "ai_assigned",
        "reassigned",
        "status_changed",
    ]
    assert after[0] == before[0]
    assert after[1] == before[1]
    assert after[2] == before[2]
