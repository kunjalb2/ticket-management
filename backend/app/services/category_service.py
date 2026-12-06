"""Category service — CRUD, activation, flag semantics (FR-001..FR-010).

Names arrive pre-trimmed from the schemas; uniqueness is checked here for a
clean 409 with the DB unique index as the backstop (research D2). Rows are
never deleted — `is_active` is the only removal mechanism (FR-008, D1).
"""

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.category import Category
from app.schemas.category import CategoryCreate, CategoryUpdate


async def _get_by_name(db: AsyncSession, name: str) -> Category | None:
    result = await db.execute(select(Category).where(Category.name == name))
    return result.scalar_one_or_none()


async def get_category(db: AsyncSession, category_id: int) -> Category:
    """Resolve by ID regardless of active state (FR-008 — historical
    references and the ticket workflow's flag lookup both come through here)."""
    result = await db.execute(select(Category).where(Category.id == category_id))
    category = result.scalar_one_or_none()
    if category is None:
        raise HTTPException(status_code=404, detail="Category not found")
    return category


async def list_categories(
    db: AsyncSession, include_inactive: bool = False
) -> list[Category]:
    stmt = select(Category).order_by(Category.name)
    if not include_inactive:
        stmt = stmt.where(Category.is_active.is_(True))
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def create_category(db: AsyncSession, data: CategoryCreate) -> Category:
    if await _get_by_name(db, data.name) is not None:
        raise HTTPException(
            status_code=409, detail="A category with this name already exists"
        )
    category = Category(
        name=data.name,
        description=data.description,
        needs_approval=data.needs_approval,
    )
    db.add(category)
    await db.commit()
    await db.refresh(category)
    return category


async def update_category(
    db: AsyncSession, category_id: int, data: CategoryUpdate
) -> Category:
    category = await get_category(db, category_id)
    if data.name is not None and data.name != category.name:
        existing = await _get_by_name(db, data.name)
        if existing is not None and existing.id != category.id:
            raise HTTPException(
                status_code=409, detail="A category with this name already exists"
            )
        category.name = data.name
    if data.description is not None:
        category.description = data.description
    if data.needs_approval is not None:
        # Explicit false lands here; None (absent) never touches the flag (FR-007).
        category.needs_approval = data.needs_approval
    await db.commit()
    await db.refresh(category)
    return category


async def set_active(db: AsyncSession, category_id: int, is_active: bool) -> Category:
    """Idempotent soft de/reactivation (research D7) — never a delete (FR-008)."""
    category = await get_category(db, category_id)
    category.is_active = is_active
    await db.commit()
    await db.refresh(category)
    return category
