"""Triage suggestion endpoints (feature 015, contracts/triage-api.md).

Thin handlers only: rule logic lives in `triage_service`. The suggest
endpoint is ALWAYS 200 — AI-side failures are typed no-suggestion outcomes,
never HTTP errors (FR-007, research D2). Insights are role-gated via
`require_role` (FR-010) — never an inline role check."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import (
    get_current_user,
    get_db_session,
    require_role,
)
from app.models.base import UserRole
from app.models.user import User
from app.schemas.triage import (
    TriageInsights,
    TriageSuggestionRequest,
    TriageSuggestionResult,
)
from app.services import triage_service

router = APIRouter(prefix="/api/tickets", tags=["triage"])

db_dep = Depends(get_db_session)
current_user = Depends(get_current_user)
leader_or_admin = Depends(require_role(UserRole.team_leader, UserRole.super_admin))


@router.post("/triage-suggestion", response_model_exclude_none=True)
async def request_triage_suggestion(
    data: TriageSuggestionRequest,
    db: AsyncSession = db_dep,
    current_user: User = current_user,
) -> TriageSuggestionResult:
    """Explicit user action only (FR-001) — any signed-in user who can
    create tickets may ask (US1). Suggest-only: zero server-side writes
    (FR-004)."""
    return await triage_service.suggest_triage(db, data.description)


@router.get("/triage-insights")
async def get_triage_insights(
    db: AsyncSession = db_dep,
    current_user: User = leader_or_admin,
) -> TriageInsights:
    """Team Leaders / Super Admins only (FR-010, US4-3 — members get 403);
    scope follows the shared ticket visibility rules (research D8)."""
    return await triage_service.get_insights(db, current_user)
