"""Authentication service — login with lockout, logout (FR-018/FR-020, D1/D4)."""

from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import (
    generate_session_token,
    hash_session_token,
    verify_password,
)
from app.core.dependencies import new_session_expiry
from app.models.auth_models import LoginAttempt, Session as SessionModel
from app.models.user import User


async def _is_locked(db: AsyncSession, email: str) -> bool:
    settings = get_settings()
    window_start = datetime.now(UTC).replace(tzinfo=None) - timedelta(
        minutes=settings.lockout_window_minutes
    )
    result = await db.execute(
        select(func.count())
        .select_from(LoginAttempt)
        .where(LoginAttempt.email == email, LoginAttempt.attempted_at >= window_start)
    )
    return (result.scalar_one()) >= settings.lockout_threshold


async def login(db: AsyncSession, email: str, password: str) -> tuple[User, str]:
    """Verify credentials and create a session. Returns (user, raw token)."""
    email = email.strip().lower()

    if await _is_locked(db, email):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many failed attempts. Try again in "
            f"{get_settings().lockout_window_minutes} minutes.",
        )

    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()

    if user is None or not user.is_active or not verify_password(
        user.password_hash, password
    ):
        db.add(LoginAttempt(email=email, attempted_at=datetime.now(UTC).replace(tzinfo=None)))
        await db.commit()
        # Generic message — no user-existence leak (FR-018 / contracts).
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    token = generate_session_token()
    db.add(
        SessionModel(
            user_id=user.id,
            token_hash=hash_session_token(token),
            expires_at=new_session_expiry(),
        )
    )
    # Successful login clears pending failed attempts (research D4).
    await db.execute(delete(LoginAttempt).where(LoginAttempt.email == email))
    await db.commit()
    return user, token


async def logout(db: AsyncSession, raw_token: str) -> None:
    await db.execute(
        delete(SessionModel).where(
            SessionModel.token_hash == hash_session_token(raw_token)
        )
    )
    await db.commit()


async def delete_user_sessions(db: AsyncSession, user_id: int) -> None:
    """Terminate every session of a user — deactivation / password reset."""
    await db.execute(delete(SessionModel).where(SessionModel.user_id == user_id))
