"""User service — CRUD, deactivation, password reset (FR-006..FR-011, FR-020)."""

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.base import UserRole
from app.models.team import Team
from app.models.user import User
from app.schemas.user import UserCreate, UserUpdate
from app.core.security import hash_password
from app.services.auth_service import delete_user_sessions


async def get_user(db: AsyncSession, user_id: int) -> User:
    result = await db.execute(
        select(User)
        .where(User.id == user_id)
        .options(selectinload(User.team), selectinload(User.skill_profile))
    )
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user


async def _email_taken(db: AsyncSession, email: str, exclude_user_id: int | None = None) -> bool:
    stmt = select(func.count()).select_from(User).where(User.email == email)
    if exclude_user_id is not None:
        stmt = stmt.where(User.id != exclude_user_id)
    result = await db.execute(stmt)
    return bool(result.scalar_one())


async def _validate_team(
    db: AsyncSession, team_id: int | None, role: UserRole
) -> None:
    if role == UserRole.super_admin:
        if team_id is not None:
            raise HTTPException(
                status_code=422,
                detail="super_admin must not be assigned to a team",
            )
        return  # super_admin must have no team (FR-009)
    if team_id is None:
        raise HTTPException(status_code=422, detail="team_id is required for this role")
    team = await db.get(Team, team_id)
    if team is None:
        raise HTTPException(status_code=422, detail="Team not found")
    if not team.is_active:
        # Deactivated teams are not selectable for new assignments (FR-003).
        raise HTTPException(
            status_code=422, detail="Cannot assign users to an inactive team"
        )


async def _is_last_active_super_admin(db: AsyncSession, user_id: int) -> bool:
    result = await db.execute(
        select(func.count())
        .select_from(User)
        .where(
            User.role == UserRole.super_admin,
            User.is_active.is_(True),
            User.id != user_id,
        )
    )
    return result.scalar_one() == 0


async def create_user(db: AsyncSession, data: UserCreate) -> User:
    email = data.email.strip().lower()
    if await _email_taken(db, email):
        raise HTTPException(status_code=409, detail="A user with this email already exists")
    role = UserRole(data.role.value)
    await _validate_team(db, data.team_id, role)
    user = User(
        full_name=data.full_name,
        email=email,
        password_hash=hash_password(data.password),
        role=role,
        team_id=data.team_id,
        is_active=True,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user, ["team"])
    return user


async def update_user(db: AsyncSession, user_id: int, data: UserUpdate) -> User:
    user = await get_user(db, user_id)
    role = UserRole(data.role.value) if data.role is not None else user.role

    # FR-010: the last active super_admin cannot be deactivated or demoted.
    losing_admin = (data.is_active is False or role != UserRole.super_admin) and (
        user.role == UserRole.super_admin and user.is_active
    )
    if losing_admin and await _is_last_active_super_admin(db, user.id):
        raise HTTPException(
            status_code=422,
            detail="At least one active Super Admin must remain",
        )

    if data.email is not None:
        email = data.email.strip().lower()
        if email != user.email and await _email_taken(db, email, exclude_user_id=user.id):
            raise HTTPException(
                status_code=409, detail="A user with this email already exists"
            )
        user.email = email
    if data.full_name is not None:
        user.full_name = data.full_name
    if data.role is not None:
        user.role = role
    if data.team_id is not None or data.role is not None:
        await _validate_team(db, data.team_id or user.team_id, role)
        user.team_id = data.team_id
    if data.is_active is not None:
        user.is_active = data.is_active
        if not data.is_active:
            # Sessions terminate immediately on deactivation (FR-011).
            await delete_user_sessions(db, user.id)
    await db.commit()
    await db.refresh(user, ["team"])
    return user


async def reset_password(db: AsyncSession, user_id: int, new_password: str) -> None:
    user = await get_user(db, user_id)
    user.password_hash = hash_password(new_password)
    # Active sessions are invalidated on password reset (FR-020).
    await delete_user_sessions(db, user.id)
    await db.commit()


async def list_users(
    db: AsyncSession,
    team_id: int | None = None,
    role: UserRole | None = None,
    include_inactive: bool = True,
) -> list[User]:
    stmt = (
        select(User)
        .options(selectinload(User.team), selectinload(User.skill_profile))
        .order_by(User.full_name)
    )
    if team_id is not None:
        stmt = stmt.where(User.team_id == team_id)
    if role is not None:
        stmt = stmt.where(User.role == role)
    if not include_inactive:
        stmt = stmt.where(User.is_active.is_(True))
    result = await db.execute(stmt)
    return list(result.scalars().all())
