"""Request-scoped dependencies: DB session, current user, role gates (FR-012).

This module is the single enforcement point for authentication and
authorization (research D8): routers declare required roles here, and every
request is checked server-side regardless of what any client permits.
"""

from collections.abc import AsyncGenerator, Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import Cookie, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import hash_session_token
from app.models.auth_models import Session as SessionModel
from app.models.base import UserRole
from app.models.user import User

SESSION_COOKIE = "tm_session"


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    async for s in get_db():
        yield s


async def get_current_user(
    tm_session: str | None = Cookie(default=None, alias=SESSION_COOKIE),
    db: AsyncSession = Depends(get_db_session),
) -> User:
    if not tm_session:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated"
        )
    token_hash = hash_session_token(tm_session)
    result = await db.execute(
        select(SessionModel).where(SessionModel.token_hash == token_hash)
    )
    session_row = result.scalar_one_or_none()
    if (
        session_row is None
        or session_row.expires_at.replace(tzinfo=UTC) < datetime.now(UTC)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated"
        )
    user = await db.get(User, session_row.user_id)
    if user is None or not user.is_active:
        # Deactivated users are cut off immediately (FR-011).
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated"
        )
    return user


def require_role(*roles: UserRole) -> Callable[..., Any]:
    """Dependency factory: 403 unless the caller holds one of `roles` (FR-012)."""

    async def checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action",
            )
        return current_user

    return checker


def new_session_expiry() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None) + timedelta(
        days=get_settings().session_ttl_days
    )
