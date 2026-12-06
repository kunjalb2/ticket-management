"""Issue category endpoints — contracts/api.md (feature 002).

Mutations are Super Admin only (FR-012); reads are available to every
authenticated user. GET-by-ID resolves inactive categories on purpose —
that is the historical-reference contract the ticket workflow consumes
(FR-008, research D4/D6).
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_db_session, get_current_user, require_role
from app.models.base import UserRole
from app.models.category import Category
from app.models.user import User
from app.schemas.category import CategoryCreate, CategoryOut, CategoryUpdate
from app.services import category_service

router = APIRouter(prefix="/api/categories", tags=["categories"])

super_admin = Depends(require_role(UserRole.super_admin))
db_dep = Depends(get_db_session)


def _category_response(category: Category) -> CategoryOut:
    return CategoryOut.model_validate(category)


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_category(
    data: CategoryCreate,
    db: AsyncSession = db_dep,
    current_user: User = super_admin,
) -> CategoryOut:
    return _category_response(await category_service.create_category(db, data))


@router.get("")
async def list_categories(
    include_inactive: bool = Query(default=False),
    db: AsyncSession = db_dep,
    current_user: User = Depends(get_current_user),
) -> list[CategoryOut]:
    """Active categories for every signed-in user (FR-011); the inactive
    view is a Super Admin management listing (FR-009, research D4)."""
    if include_inactive and current_user.role != UserRole.super_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to perform this action",
        )
    rows = await category_service.list_categories(
        db, include_inactive=include_inactive
    )
    return [_category_response(c) for c in rows]


@router.get("/{category_id}")
async def get_category(
    category_id: int,
    db: AsyncSession = db_dep,
    current_user: User = Depends(get_current_user),
) -> CategoryOut:
    """Resolve by ID regardless of active state — historical references and
    the ticket workflow's approval lookup both come through here (FR-008)."""
    return _category_response(await category_service.get_category(db, category_id))


@router.patch("/{category_id}")
async def update_category(
    category_id: int,
    data: CategoryUpdate,
    db: AsyncSession = db_dep,
    current_user: User = super_admin,
) -> CategoryOut:
    return _category_response(
        await category_service.update_category(db, category_id, data)
    )


@router.post("/{category_id}/deactivate")
async def deactivate_category(
    category_id: int,
    db: AsyncSession = db_dep,
    current_user: User = super_admin,
) -> CategoryOut:
    return _category_response(await category_service.set_active(db, category_id, False))


@router.post("/{category_id}/reactivate")
async def reactivate_category(
    category_id: int,
    db: AsyncSession = db_dep,
    current_user: User = super_admin,
) -> CategoryOut:
    return _category_response(await category_service.set_active(db, category_id, True))
