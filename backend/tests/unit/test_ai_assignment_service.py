"""Unit tests for the AI assignment service (feature 004, FR-001/002/005/007/008).

The adapter seam is stubbed — no live OpenAI call (research D9). The session
factory seam is rebound to the per-test rolled-back session.
"""

from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.skill_profile import SkillProfile
from app.models.ticket import TicketStatus
from app.models.ticket_history import HistoryEventType, TicketHistory
from app.schemas.ai_recommendation import (
    CandidateProfile,
    RecommendationResponse,
)
from app.services import ai_assignment_service
from app.services import openai_client_adapter
from tests.conftest import make_ticket
from tests.helpers import make_team, make_user

TEST_KEY = "unit-test-key"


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


@pytest.fixture(autouse=True)
def ai_enabled(monkeypatch: pytest.MonkeyPatch):
    settings = ai_assignment_service.get_settings()
    monkeypatch.setattr(settings, "openai_api_key", TEST_KEY, raising=False)


@pytest.fixture
def use_test_session(db: AsyncSession, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(
        ai_assignment_service, "_factory", lambda: FactoryStub(db)
    )


async def make_profile(
    db: AsyncSession, user_id: int, skills: list[str]
) -> None:
    db.add(
        SkillProfile(
            user_id=user_id,
            skills=skills,
            years_experience=5,
            bio=f"Bio mentioning {', '.join(skills)}.",
        )
    )
    await db.flush()


def recommendation_for(member_id: int) -> RecommendationResponse:
    return RecommendationResponse.model_validate(
        {
            "recommended_member_id": member_id,
            "confidence": 0.9,
            "reasoning": "Skills match.",
            "ranked_alternatives": [],
        }
    )


@pytest.fixture
def stub_recommend(monkeypatch: pytest.MonkeyPatch):
    """Replace the adapter seam; returns a recorder for the call args."""
    calls: dict[str, Any] = {}

    async def fake_recommend(
        category_name: str,
        description: str,
        candidates: list[CandidateProfile],
    ) -> RecommendationResponse:
        calls["category_name"] = category_name
        calls["description"] = description
        calls["candidates"] = candidates
        return calls["response"]

    monkeypatch.setattr(openai_client_adapter, "recommend", fake_recommend)
    return calls


class TestHappyPath:
    @pytest.mark.asyncio
    async def test_recommended_member_gets_assigned_with_full_detail(
        self,
        db: AsyncSession,
        use_test_session,
        stub_recommend,
    ) -> None:
        support = await make_team(db, name="Support")
        sam = await make_user(
            db, email="sam@example.com", team_id=support.id
        )
        await make_profile(db, sam.id, ["mysql", "performance"])
        alex = await make_user(
            db, email="alex@example.com", team_id=support.id
        )
        await make_profile(db, alex.id, ["ui", "css"])
        requester = await make_user(db, email="req@example.com")
        from app.models.category import Category

        category = Category(name="Bug", needs_approval=False, is_active=True)
        db.add(category)
        await db.flush()
        ticket = await make_ticket(
            db, requester, category, description="MySQL slow queries"
        )

        stub_recommend["response"] = recommendation_for(sam.id)
        await ai_assignment_service.run_for_ticket(ticket.id)

        await db.refresh(ticket)
        assert ticket.status == TicketStatus.open
        assert ticket.assigned_to == sam.id

        entries = (
            (
                await db.execute(
                    select(TicketHistory)
                    .where(TicketHistory.ticket_id == ticket.id)
                    .order_by(TicketHistory.id)
                )
            )
            .scalars()
            .all()
        )
        ai_entries = [
            e for e in entries if e.event_type == HistoryEventType.ai_assigned
        ]
        assert len(ai_entries) == 1
        entry = ai_entries[0]
        assert entry.actor_id is None  # FR-007: no human actor
        assert entry.new_assignee_id == sam.id
        detail = entry.detail
        assert detail["model"] == ai_assignment_service.get_settings().openai_model
        assert detail["recommended_member_id"] == sam.id
        assert detail["confidence"] == pytest.approx(0.9)
        assert detail["reasoning"] == "Skills match."
        assert "ranked_alternatives" in detail
        assert detail["inputs_summary"]["profiles_provided"] == 2
        assert detail["inputs_summary"]["category_name"] == "Bug"
        assert (
            detail["inputs_summary"]["description_excerpt"]
            == "MySQL slow queries"
        )

    @pytest.mark.asyncio
    async def test_all_profiled_members_gathered_into_request(
        self,
        db: AsyncSession,
        use_test_session,
        stub_recommend,
    ) -> None:
        support = await make_team(db, name="Support")
        sam = await make_user(db, email="sam@example.com", team_id=support.id)
        await make_profile(db, sam.id, ["mysql"])
        alex = await make_user(db, email="alex@example.com", team_id=support.id)
        await make_profile(db, alex.id, ["css"])
        requester = await make_user(db, email="req@example.com")
        from app.models.category import Category

        category = Category(name="Bug", needs_approval=False, is_active=True)
        db.add(category)
        await db.flush()
        ticket = await make_ticket(db, requester, category)

        stub_recommend["response"] = recommendation_for(sam.id)
        await ai_assignment_service.run_for_ticket(ticket.id)

        candidates = stub_recommend["candidates"]
        assert sorted(c.member_id for c in candidates) == [sam.id, alex.id]
        assert stub_recommend["category_name"] == "Bug"
        assert stub_recommend["description"] == ticket.description


class TestGuardClauses:
    @pytest.mark.asyncio
    async def test_already_assigned_ticket_is_untouched(
        self,
        db: AsyncSession,
        use_test_session,
        stub_recommend,
    ) -> None:
        """FR-008: a ticket that left the assignment stage is left alone —
        no assignment, no history entry (spec edge case: silent discard)."""
        support = await make_team(db, name="Support")
        sam = await make_user(db, email="sam@example.com", team_id=support.id)
        await make_profile(db, sam.id, ["mysql"])
        alex = await make_user(db, email="alex@example.com", team_id=support.id)
        await make_profile(db, alex.id, ["css"])
        requester = await make_user(db, email="req@example.com")
        from app.models.category import Category

        category = Category(name="Bug", needs_approval=False, is_active=True)
        db.add(category)
        await db.flush()
        ticket = await make_ticket(db, requester, category)
        ticket.assigned_to = alex.id
        await db.commit()

        before = (
            (
                await db.execute(
                    select(TicketHistory).where(
                        TicketHistory.ticket_id == ticket.id
                    )
                )
            )
            .scalars()
            .all()
        )
        stub_recommend["response"] = recommendation_for(sam.id)
        await ai_assignment_service.run_for_ticket(ticket.id)

        await db.refresh(ticket)
        assert ticket.assigned_to == alex.id
        after = (
            (
                await db.execute(
                    select(TicketHistory).where(
                        TicketHistory.ticket_id == ticket.id
                    )
                )
            )
            .scalars()
            .all()
        )
        assert len(after) == len(before)

    @pytest.mark.asyncio
    async def test_non_open_ticket_is_untouched(
        self,
        db: AsyncSession,
        use_test_session,
        stub_recommend,
    ) -> None:
        support = await make_team(db, name="Support")
        sam = await make_user(db, email="sam@example.com", team_id=support.id)
        await make_profile(db, sam.id, ["mysql"])
        requester = await make_user(db, email="req@example.com")
        from app.models.category import Category

        category = Category(
            name="Access Request", needs_approval=True, is_active=True
        )
        db.add(category)
        await db.flush()
        ticket = await make_ticket(db, requester, category)
        assert ticket.status == TicketStatus.pending_approval

        stub_recommend["response"] = recommendation_for(sam.id)
        await ai_assignment_service.run_for_ticket(ticket.id)

        await db.refresh(ticket)
        assert ticket.assigned_to is None
        entries = (
            (
                await db.execute(
                    select(TicketHistory).where(
                        TicketHistory.ticket_id == ticket.id
                    )
                )
            )
            .scalars()
            .all()
        )
        assert not any(
            e.event_type
            in (HistoryEventType.ai_assigned, HistoryEventType.ai_fallback)
            for e in entries
        )

    @pytest.mark.asyncio
    async def test_unknown_ticket_is_a_no_op(
        self, db: AsyncSession, use_test_session, stub_recommend
    ) -> None:
        stub_recommend["response"] = recommendation_for(1)
        await ai_assignment_service.run_for_ticket(999_999)  # no raise


# --- US2: fallback paths (FR-003/FR-004/FR-013/FR-014) ------------------------


class FallbackScenario:
    """Support team, two profiled members, requester, open ticket."""

    def __init__(
        self,
        db: AsyncSession,
        ticket: object,
        sam: object,
        alex: object,
        requester: object,
    ) -> None:
        self.db = db
        self.ticket = ticket
        self.sam = sam
        self.alex = alex
        self.requester = requester


async def make_fallback_scenario(db: AsyncSession) -> FallbackScenario:
    from app.models.category import Category

    support = await make_team(db, name="Support")
    sam = await make_user(db, email="sam@example.com", team_id=support.id)
    await make_profile(db, sam.id, ["mysql"])
    alex = await make_user(db, email="alex@example.com", team_id=support.id)
    await make_profile(db, alex.id, ["css"])
    requester = await make_user(db, email="req@example.com")
    category = Category(name="Bug", needs_approval=False, is_active=True)
    db.add(category)
    await db.flush()
    ticket = await make_ticket(
        db, requester, category, description="MySQL slow queries"
    )
    return FallbackScenario(db, ticket, sam, alex, requester)


async def fallback_detail(scenario: FallbackScenario) -> dict:
    entries = (
        (
            await scenario.db.execute(
                select(TicketHistory).where(
                    TicketHistory.ticket_id == scenario.ticket.id
                )
            )
        )
        .scalars()
        .all()
    )
    details = [
        e.detail
        for e in entries
        if e.event_type == HistoryEventType.ai_fallback
    ]
    assert len(details) == 1
    return details[0]


@pytest.fixture
def stub_recommend_error(monkeypatch: pytest.MonkeyPatch):
    """Adapter seam that raises the given error; records whether called."""
    calls: dict[str, Any] = {"called": False}

    async def fake_recommend(
        category_name: str,
        description: str,
        candidates: list,
    ) -> RecommendationResponse:
        calls["called"] = True
        raise calls["error"]

    monkeypatch.setattr(openai_client_adapter, "recommend", fake_recommend)
    return calls


class TestAdapterFailureFallbacks:
    @pytest.mark.asyncio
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
    async def test_adapter_error_records_matching_fallback(
        self,
        db: AsyncSession,
        use_test_session,
        stub_recommend_error,
        error: Exception,
        expected_reason: str,
    ) -> None:
        scenario = await make_fallback_scenario(db)
        stub_recommend_error["error"] = error

        await ai_assignment_service.run_for_ticket(scenario.ticket.id)

        detail = await fallback_detail(scenario)
        assert detail["reason"] == expected_reason
        # The model is recorded — the failure happened after a call attempt.
        assert (
            detail["model"]
            == ai_assignment_service.get_settings().openai_model
        )
        await db.refresh(scenario.ticket)
        assert scenario.ticket.assigned_to is None
        assert scenario.ticket.status == TicketStatus.open


class TestSkipFallbacks:
    @pytest.mark.asyncio
    async def test_candidate_not_on_support_team_falls_back(
        self,
        db: AsyncSession,
        use_test_session,
        stub_recommend,
    ) -> None:
        """FR-004: a recommendation naming a non-Support member is not
        actionable — candidate_not_eligible, ticket stays unassigned."""
        scenario = await make_fallback_scenario(db)
        stub_recommend["response"] = recommendation_for(scenario.requester.id)

        await ai_assignment_service.run_for_ticket(scenario.ticket.id)

        detail = await fallback_detail(scenario)
        assert detail["reason"] == "candidate_not_eligible"
        await db.refresh(scenario.ticket)
        assert scenario.ticket.assigned_to is None

    @pytest.mark.asyncio
    async def test_inactive_candidate_falls_back(
        self,
        db: AsyncSession,
        use_test_session,
        stub_recommend,
    ) -> None:
        scenario = await make_fallback_scenario(db)
        scenario.sam.is_active = False  # deactivated after profiling
        await db.commit()
        stub_recommend["response"] = recommendation_for(scenario.sam.id)

        await ai_assignment_service.run_for_ticket(scenario.ticket.id)

        detail = await fallback_detail(scenario)
        assert detail["reason"] == "candidate_not_eligible"

    @pytest.mark.asyncio
    async def test_zero_active_members_short_circuits(
        self,
        db: AsyncSession,
        use_test_session,
        stub_recommend_error,
    ) -> None:
        """No profiled active Support members → no_active_members and no
        adapter call (research D8 reason list)."""
        scenario = await make_fallback_scenario(db)
        scenario.sam.is_active = False
        scenario.alex.is_active = False
        await db.commit()

        await ai_assignment_service.run_for_ticket(scenario.ticket.id)

        detail = await fallback_detail(scenario)
        assert detail["reason"] == "no_active_members"
        assert detail["model"] is None  # no call was attempted
        assert stub_recommend_error["called"] is False

    @pytest.mark.asyncio
    async def test_empty_api_key_disables_flow(
        self,
        db: AsyncSession,
        use_test_session,
        stub_recommend_error,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Empty key → disabled, no adapter call (research D8)."""
        settings = ai_assignment_service.get_settings()
        monkeypatch.setattr(settings, "openai_api_key", "", raising=False)
        scenario = await make_fallback_scenario(db)

        await ai_assignment_service.run_for_ticket(scenario.ticket.id)

        detail = await fallback_detail(scenario)
        assert detail["reason"] == "disabled"
        assert detail["model"] is None
        assert stub_recommend_error["called"] is False
