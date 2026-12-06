"""AI assignment service — feature 004 (research D4/D7/D8).

Single readable path: background task → this module → `openai_client_adapter`
(typed Pydantic out) → `ticket_service.assign_ticket_ai`. The task runs after
the create/approve response with its own DB session; no in-process state
survives it (research D4). Every failure mode — including a missing API key —
degrades to an `ai_fallback` history entry; no exception ever escapes
`run_for_ticket` (FR-013).
"""

import logging
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings, get_settings
from app.core.database import get_session_factory
from app.models.base import UserRole
from app.models.category import Category
from app.models.skill_profile import SkillProfile
from app.models.team import Team
from app.models.ticket import Ticket, TicketStatus
from app.models.user import User
from app.schemas.ai_recommendation import (
    AiFallbackDetail,
    AiFallbackReason,
    AiInputsSummary,
    CandidateProfile,
    RecommendationResponse,
)
from app.services import openai_client_adapter
from app.services import ticket_service
from app.services.openai_client_adapter import (
    AiInvalidResponse,
    AiTimeout,
    AiUnavailable,
)
from app.services.skill_profile_service import SUPPORT_TEAM_NAME

logger = logging.getLogger(__name__)


def _factory() -> async_sessionmaker[AsyncSession]:
    """Session factory for the background task's own session. Module-level
    seam: integration tests rebind this to the per-test session."""
    return get_session_factory()


def _rule_disqualifies(candidate: CandidateProfile) -> bool:
    """Reserved hook for the spec's configurable rules (FR-006) — no rule
    set exists in this version, so no candidate is ever disqualified
    (data-model.md). A future workload-cap feature implements its check
    here and the flow surfaces `rule_disqualified`."""
    return False


def _format_candidate_skills(skills: list[Any]) -> list[str]:
    """Format structured skill objects or legacy strings into descriptive strings."""
    formatted: list[str] = []
    for s in skills:
        if isinstance(s, dict):
            name = str(s.get("name", "")).strip()
            prof = s.get("proficiency")
            if prof:
                formatted.append(f"{name} ({prof})")
            elif name:
                formatted.append(name)
        elif isinstance(s, str):
            cleaned = s.strip()
            if cleaned:
                formatted.append(cleaned)
    return formatted


async def _gather_candidates(db: AsyncSession) -> list[CandidateProfile]:
    """Active Support members that have a skill/bio profile (FR-001)."""
    result = await db.execute(
        select(User, SkillProfile)
        .join(Team, Team.id == User.team_id)
        .join(SkillProfile, SkillProfile.user_id == User.id)
        .where(
            Team.name.ilike(SUPPORT_TEAM_NAME),
            User.is_active.is_(True),
            User.role.in_([UserRole.team_member, UserRole.team_leader]),
        )
        .order_by(User.id)
    )
    return [
        CandidateProfile(
            member_id=user.id,
            full_name=user.full_name,
            skills=_format_candidate_skills(profile.skills),
            years_experience=profile.years_experience,
            bio=profile.bio,
        )
        for user, profile in result.all()
    ]


async def _record_fallback(
    db: AsyncSession, ticket_id: int, reason: AiFallbackReason, model: str | None
) -> None:
    await ticket_service.record_ai_fallback(
        db, ticket_id, AiFallbackDetail(reason=reason, model=model)
    )


async def _run(ticket_id: int, settings: Settings) -> None:
    async with _factory()() as db:
        ticket = (
            await db.execute(select(Ticket).where(Ticket.id == ticket_id))
        ).scalar_one_or_none()
        if ticket is None:
            return
        if not settings.openai_api_key:
            await _record_fallback(
                db, ticket_id, AiFallbackReason.disabled, None
            )
            return

        category = await db.get(Category, ticket.category_id)
        category_name = category.name if category is not None else "Uncategorized"
        candidates = await _gather_candidates(db)
        if not candidates:
            await _record_fallback(
                db, ticket_id, AiFallbackReason.no_active_members, None
            )
            return
        eligible = [c for c in candidates if not _rule_disqualifies(c)]
        if not eligible:
            await _record_fallback(
                db, ticket_id, AiFallbackReason.rule_disqualified, None
            )
            return

        try:
            recommendation = await openai_client_adapter.recommend(
                category_name, ticket.description, eligible
            )
        except AiTimeout:
            await _record_fallback(
                db, ticket_id, AiFallbackReason.timeout, settings.openai_model
            )
            return
        except AiUnavailable:
            await _record_fallback(
                db,
                ticket_id,
                AiFallbackReason.unavailable,
                settings.openai_model,
            )
            return
        except AiInvalidResponse:
            await _record_fallback(
                db,
                ticket_id,
                AiFallbackReason.invalid_response,
                settings.openai_model,
            )
            return

        if _rule_disqualifies(_recommended_candidate(recommendation, eligible)):
            await _record_fallback(
                db,
                ticket_id,
                AiFallbackReason.rule_disqualified,
                settings.openai_model,
            )
            return

        inputs_summary = AiInputsSummary(
            category_name=category_name,
            description_excerpt=ticket.description[:200],
            profiles_provided=len(eligible),
        )
        # Reset transaction snapshot after long external AI call to see fresh human mutations (FR-008)
        await db.rollback()
        outcome = await ticket_service.assign_ticket_ai(
            db,
            ticket_id,
            recommendation,
            model=settings.openai_model,
            inputs_summary=inputs_summary,
        )
        if outcome is ticket_service.AiAssignOutcome.candidate_not_eligible:
            await _record_fallback(
                db,
                ticket_id,
                AiFallbackReason.candidate_not_eligible,
                settings.openai_model,
            )
        # stale → silent discard (FR-008): a human or a previous task
        # resolved the ticket first; no history entry (spec edge case).


def _recommended_candidate(
    recommendation: RecommendationResponse, candidates: list[CandidateProfile]
) -> CandidateProfile:
    """Stand-in candidate for the rule check; a recommendation naming an id
    outside the candidate list is caught later by the in-lock eligibility
    re-check (candidate_not_eligible)."""
    for candidate in candidates:
        if candidate.member_id == recommendation.recommended_member_id:
            return candidate
    return CandidateProfile(
        member_id=recommendation.recommended_member_id,
        full_name="",
        skills=[],
        years_experience=0,
        bio="",
    )


async def run_for_ticket(ticket_id: int) -> None:
    """Entry point for the router's background task. The ticket must already
    be OPEN and unassigned (create in a no-approval category, or approval).
    Never raises (FR-013): any unexpected error is logged and the ticket is
    left OPEN/unassigned in the manual flow — behaviorally identical to an
    AI outage (research D4)."""
    settings = get_settings()
    try:
        await _run(ticket_id, settings)
    except Exception:
        logger.exception(
            "AI assignment task failed for ticket %s; leaving the ticket "
            "OPEN/unassigned in the manual flow",
            ticket_id,
        )
