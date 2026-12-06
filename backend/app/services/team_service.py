"""Team service — CRUD, activation, leadership (FR-001..FR-005).

Leadership is the many-to-many `team_leaders` junction (clarified 2026-10-30,
research D9): any number of leaders per team, one person may lead many teams,
leadership is independent of membership.
"""

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.base import UserRole
from app.models.team import Team
from app.models.team_leader import TeamLeader
from app.models.user import User
from app.schemas.user import UserSummary
from app.schemas.team import LedTeam, TeamCreate, TeamOut, TeamUpdate


async def _get_by_name(db: AsyncSession, name: str) -> Team | None:
    result = await db.execute(select(Team).where(Team.name == name))
    return result.scalar_one_or_none()


async def get_team(db: AsyncSession, team_id: int) -> Team:
    result = await db.execute(
        select(Team)
        .where(Team.id == team_id)
        .options(selectinload(Team.leaders))
    )
    team = result.scalar_one_or_none()
    if team is None:
        raise HTTPException(status_code=404, detail="Team not found")
    return team


async def list_teams(db: AsyncSession, include_inactive: bool = True) -> list[Team]:
    stmt = select(Team).options(selectinload(Team.leaders)).order_by(Team.name)
    if not include_inactive:
        stmt = stmt.where(Team.is_active.is_(True))
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def create_team(db: AsyncSession, data: TeamCreate) -> Team:
    if await _get_by_name(db, data.name) is not None:
        raise HTTPException(status_code=409, detail="A team with this name already exists")
    team = Team(name=data.name, description=data.description)
    db.add(team)
    await db.commit()
    await db.refresh(team, ["leaders"])
    return team


async def update_team(db: AsyncSession, team_id: int, data: TeamUpdate) -> Team:
    team = await get_team(db, team_id)
    if data.name is not None and data.name != team.name:
        existing = await _get_by_name(db, data.name)
        if existing is not None and existing.id != team.id:
            raise HTTPException(
                status_code=409, detail="A team with this name already exists"
            )
        team.name = data.name
    if data.description is not None:
        team.description = data.description
    await db.commit()
    await db.refresh(team, ["leaders"])
    return team


async def set_active(db: AsyncSession, team_id: int, is_active: bool) -> Team:
    team = await get_team(db, team_id)
    team.is_active = is_active
    await db.commit()
    await db.refresh(team, ["leaders"])
    return team


async def add_leader(db: AsyncSession, team_id: int, user_id: int) -> Team:
    """Assign a leader. Eligibility (clarified Q3): active user with the
    team_leader role; leadership does not require membership. No limit on
    leaders per team or teams per leader (clarified Q2/Q4)."""
    team = await get_team(db, team_id)
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    if not user.is_active or user.role != UserRole.team_leader:
        raise HTTPException(
            status_code=422,
            detail="Leader must be an active user with the Team Leader role",
        )
    if not team.is_active:
        raise HTTPException(
            status_code=422, detail="Cannot assign leaders to an inactive team"
        )
    if any(l.id == user_id for l in team.leaders):
        raise HTTPException(status_code=409, detail="User already leads this team")
    db.add(TeamLeader(team_id=team.id, user_id=user.id))
    await db.commit()
    await db.refresh(team, ["leaders"])
    return team


async def remove_leader(db: AsyncSession, team_id: int, user_id: int) -> Team:
    team = await get_team(db, team_id)
    link = await db.get(TeamLeader, {"team_id": team.id, "user_id": user_id})
    if link is None:
        raise HTTPException(status_code=404, detail="User is not a leader of this team")
    await db.delete(link)
    await db.commit()
    await db.refresh(team, ["leaders"])
    return team


async def member_count(db: AsyncSession, team_id: int) -> int:
    result = await db.execute(
        select(func.count()).select_from(User).where(User.team_id == team_id)
    )
    return int(result.scalar_one())


def team_read_schema(team: Team, count: int) -> TeamOut:
    """Build the typed Team response (leaders + member count)."""
    return TeamOut(
        id=team.id,
        name=team.name,
        description=team.description,
        is_active=team.is_active,
        leaders=[
            UserSummary(id=leader.id, full_name=leader.full_name)
            for leader in team.leaders
        ],
        member_count=count,
    )


def led_team_schema(team: Team) -> LedTeam:
    return LedTeam(id=team.id, name=team.name)
