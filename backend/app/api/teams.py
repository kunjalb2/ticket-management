"""Team management endpoints — Super Admin only (contracts/api.md)."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_db_session, require_role
from app.models.base import UserRole
from app.models.team import Team
from app.models.user import User
from app.schemas.team import LedTeam, TeamOut, LeaderAssign, TeamCreate, TeamUpdate
from app.services import team_service

router = APIRouter(prefix="/api/teams", tags=["teams"])

super_admin = Depends(require_role(UserRole.super_admin))
db_dep = Depends(get_db_session)


async def _team_response(db: AsyncSession, team: Team) -> TeamOut:
    count = await team_service.member_count(db, team.id)
    return team_service.team_read_schema(team, count)


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_team(
    data: TeamCreate,
    db: AsyncSession = db_dep,
    current_user: User = super_admin,
) -> TeamOut:
    team = await team_service.create_team(db, data)
    return await _team_response(db, team)


@router.get("")
async def list_teams(
    include_inactive: bool = Query(default=True),
    db: AsyncSession = db_dep,
    current_user: User = super_admin,
) -> list[TeamOut]:
    teams = await team_service.list_teams(db, include_inactive=include_inactive)
    return [await _team_response(db, t) for t in teams]


@router.get("/led")
async def list_led_teams(
    db: AsyncSession = db_dep,
    current_user: User = Depends(require_role(UserRole.team_leader)),
) -> list[LedTeam]:
    """Teams the caller leads — a leader may lead several (FR-005, clarified)."""
    await db.refresh(current_user, ["led_teams"])
    return [team_service.led_team_schema(t) for t in current_user.led_teams]


@router.get("/{team_id}")
async def get_team(
    team_id: int,
    db: AsyncSession = db_dep,
    current_user: User = super_admin,
) -> TeamOut:
    team = await team_service.get_team(db, team_id)
    return await _team_response(db, team)


@router.patch("/{team_id}")
async def update_team(
    team_id: int,
    data: TeamUpdate,
    db: AsyncSession = db_dep,
    current_user: User = super_admin,
) -> TeamOut:
    team = await team_service.update_team(db, team_id, data)
    return await _team_response(db, team)


@router.post("/{team_id}/deactivate")
async def deactivate_team(
    team_id: int,
    db: AsyncSession = db_dep,
    current_user: User = super_admin,
) -> TeamOut:
    team = await team_service.set_active(db, team_id, is_active=False)
    return await _team_response(db, team)


@router.post("/{team_id}/reactivate")
async def reactivate_team(
    team_id: int,
    db: AsyncSession = db_dep,
    current_user: User = super_admin,
) -> TeamOut:
    team = await team_service.set_active(db, team_id, is_active=True)
    return await _team_response(db, team)


@router.post("/{team_id}/leaders")
async def add_leader(
    team_id: int,
    data: LeaderAssign,
    db: AsyncSession = db_dep,
    current_user: User = super_admin,
) -> TeamOut:
    team = await team_service.add_leader(db, team_id, data.user_id)
    return await _team_response(db, team)


@router.delete("/{team_id}/leaders/{user_id}")
async def remove_leader(
    team_id: int,
    user_id: int,
    db: AsyncSession = db_dep,
    current_user: User = super_admin,
) -> TeamOut:
    team = await team_service.remove_leader(db, team_id, user_id)
    return await _team_response(db, team)
