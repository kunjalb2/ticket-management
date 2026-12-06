"""User management endpoints — Super Admin only (contracts/api.md)."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db_session, require_role
from app.models.base import UserRole
from app.models.user import User
from app.schemas.user import PasswordReset, UserCreate, UserPublic, UserUpdate
from app.schemas.user_history import UserHistoryItemOut
from app.services import skill_profile_service, user_service

router = APIRouter(prefix="/api/users", tags=["users"])

super_admin = Depends(require_role(UserRole.super_admin))
db_dep = Depends(get_db_session)


def _user_response(user: User) -> UserPublic:
    return UserPublic.model_validate(user)


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_user(
    data: UserCreate,
    db: AsyncSession = db_dep,
    current_user: User = super_admin,
) -> UserPublic:
    user = await user_service.create_user(db, data)
    return _user_response(user)


@router.get("")
async def list_users(
    team_id: int | None = Query(default=None),
    role: UserRole | None = Query(default=None),
    include_inactive: bool = Query(default=True),
    db: AsyncSession = db_dep,
    current_user: User = super_admin,
) -> list[UserPublic]:
    users = await user_service.list_users(
        db, team_id=team_id, role=role, include_inactive=include_inactive
    )
    return [_user_response(u) for u in users]


@router.get("/{user_id}")
async def get_user(
    user_id: int,
    db: AsyncSession = db_dep,
    current_user: User = super_admin,
) -> UserPublic:
    return _user_response(await user_service.get_user(db, user_id))


@router.patch("/{user_id}")
async def update_user(
    user_id: int,
    data: UserUpdate,
    db: AsyncSession = db_dep,
    current_user: User = super_admin,
) -> UserPublic:
    user = await user_service.update_user(db, user_id, data)
    return _user_response(user)


@router.post("/{user_id}/reset-password", status_code=status.HTTP_204_NO_CONTENT)
async def reset_password(
    user_id: int,
    data: PasswordReset,
    db: AsyncSession = db_dep,
    current_user: User = super_admin,
) -> None:
    await user_service.reset_password(db, user_id, data.new_password)


@router.get("/{user_id}/history", response_model=list[UserHistoryItemOut])
async def get_user_history(
    user_id: int,
    db: AsyncSession = db_dep,
    current_user: User = Depends(get_current_user),
) -> list[UserHistoryItemOut]:
    return await skill_profile_service.get_user_history(
        db, actor=current_user, user_id=user_id
    )
