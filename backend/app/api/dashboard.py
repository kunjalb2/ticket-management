"""Dashboard endpoint — contracts/api.md (feature 005).

Read-only: the payload is fully determined server-side by the caller's
role/team (FR-001/FR-006); every figure is computed at read time.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db_session
from app.models.user import User
from app.schemas.dashboard import Dashboard
from app.services import dashboard_service

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("")
async def get_dashboard(
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> Dashboard:
    """Any authenticated user (401 otherwise); sections null per the
    contracts/api.md presence matrix."""
    return await dashboard_service.get_dashboard(db, current_user)
