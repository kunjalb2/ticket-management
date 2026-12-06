"""Team roster endpoint (FR-013/FR-014): super_admin for any team; team_leader
only for teams they lead (team_leaders row) — service-verified (US3)."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db_session
from app.models.team_leader import TeamLeader
from app.models.user import User
from app.schemas.user import MemberPublic

router = APIRouter(prefix="/api/teams", tags=["members"])


@router.get("/{team_id}/members")
async def list_members(
    team_id: int,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> list[MemberPublic]:
    if current_user.role != "super_admin":
        result = await db.execute(
            select(TeamLeader).where(
                TeamLeader.team_id == team_id, TeamLeader.user_id == current_user.id
            )
        )
        if result.scalar_one_or_none() is None:
            raise HTTPException(
                status_code=403,
                detail="You can only view rosters of teams you lead",
            )
    members = await db.execute(
        select(User).where(User.team_id == team_id).order_by(User.full_name)
    )
    return [MemberPublic.model_validate(m) for m in members.scalars().all()]
