"""Unit tests for category service rules (T006 — FR-004/FR-005/FR-007,
research D2/D3)."""

import pytest
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.category import CategoryCreate, CategoryUpdate
from app.services import category_service


async def test_create_defaults_flag_false(db: AsyncSession) -> None:
    cat = await category_service.create_category(db, CategoryCreate(name="Bug"))
    assert cat.needs_approval is False  # FR-005
    assert cat.is_active is True


async def test_create_explicit_flag_stored_verbatim(db: AsyncSession) -> None:
    cat = await category_service.create_category(
        db, CategoryCreate(name="Access Request", needs_approval=True)
    )
    assert cat.needs_approval is True


async def test_duplicate_name_trim_and_case_insensitive_409(
    db: AsyncSession,
) -> None:
    await category_service.create_category(db, CategoryCreate(name="Bug"))
    with pytest.raises(HTTPException) as exc:
        await category_service.create_category(db, CategoryCreate(name="  bug  "))
    assert exc.value.status_code == 409  # FR-004


async def test_update_applies_only_provided_fields(db: AsyncSession) -> None:
    cat = await category_service.create_category(
        db, CategoryCreate(name="Bug", description="defects", needs_approval=True)
    )
    updated = await category_service.update_category(
        db, cat.id, CategoryUpdate(needs_approval=False)
    )
    # Explicit false applies (FR-007); name/description untouched.
    assert updated.needs_approval is False
    assert updated.name == "Bug"
    assert updated.description == "defects"


async def test_update_omitted_flag_leaves_value_unchanged(
    db: AsyncSession,
) -> None:
    cat = await category_service.create_category(
        db, CategoryCreate(name="Bug", needs_approval=True)
    )
    updated = await category_service.update_category(
        db, cat.id, CategoryUpdate(description="new text")
    )
    assert updated.needs_approval is True  # absent ≠ false (FR-007)
    assert updated.description == "new text"


async def test_update_name_conflict_409(db: AsyncSession) -> None:
    await category_service.create_category(db, CategoryCreate(name="Bug"))
    other = await category_service.create_category(
        db, CategoryCreate(name="Data Fix")
    )
    with pytest.raises(HTTPException) as exc:
        await category_service.update_category(
            db, other.id, CategoryUpdate(name="  BUG ")
        )
    assert exc.value.status_code == 409


async def test_update_unknown_id_404(db: AsyncSession) -> None:
    with pytest.raises(HTTPException) as exc:
        await category_service.update_category(db, 99999, CategoryUpdate())
    assert exc.value.status_code == 404
