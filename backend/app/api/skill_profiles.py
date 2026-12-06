"""Skill profile endpoints — self and delegated management (feature 007)."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db_session
from app.models.user import User
from app.schemas.skill_profile import SkillProfileIn, SkillProfileOut
from app.services import skill_profile_service

router = APIRouter(tags=["skill-profile"])


@router.get("/api/me/skill-profile", response_model=SkillProfileOut)
async def get_my_profile(
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> SkillProfileOut:
    return await skill_profile_service.get_profile(db, current_user)


@router.put("/api/me/skill-profile", response_model=SkillProfileOut)
async def put_my_profile(
    data: SkillProfileIn,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> SkillProfileOut:
    return await skill_profile_service.upsert_profile(
        db, target_user=current_user, data=data, actor=current_user
    )


@router.get("/api/users/{user_id}/skill-profile", response_model=SkillProfileOut)
async def get_user_profile(
    user_id: int,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> SkillProfileOut:
    return await skill_profile_service.get_user_profile(
        db, actor=current_user, user_id=user_id
    )


@router.put("/api/users/{user_id}/skill-profile", response_model=SkillProfileOut)
async def put_user_profile(
    user_id: int,
    data: SkillProfileIn,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> SkillProfileOut:
    return await skill_profile_service.update_user_profile(
        db, actor=current_user, user_id=user_id, data=data
    )
