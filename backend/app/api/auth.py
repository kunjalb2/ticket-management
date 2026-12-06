"""Auth endpoints (contracts/api.md): login, logout, me."""

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.dependencies import SESSION_COOKIE, get_current_user, get_db_session
from app.models.user import User
from app.schemas.auth import LoginRequest
from app.schemas.user import UserPublic
from app.services import auth_service

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login")
async def login(
    data: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db_session),
) -> UserPublic:
    user, token = await auth_service.login(db, data.email, data.password)
    response.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        httponly=True,
        secure=get_settings().cookie_secure,
        samesite="lax",
        max_age=get_settings().session_ttl_days * 24 * 3600,
    )
    return UserPublic.model_validate(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db_session),
) -> None:
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        await auth_service.logout(db, token)
    response.delete_cookie(SESSION_COOKIE)


@router.get("/me")
async def me(current_user: User = Depends(get_current_user)) -> UserPublic:
    return UserPublic.model_validate(current_user)
