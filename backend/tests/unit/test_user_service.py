"""Unit tests for user service rules (T030 — FR-007..FR-011, FR-020)."""

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.auth_models import Session as SessionModel
from app.models.base import UserRole
from app.schemas.user import UserCreate, UserUpdate
from app.services import user_service
from tests.helpers import DEFAULT_PASSWORD, make_team, make_user


def _payload(email: str, role: UserRole, team_id: int | None) -> UserCreate:
    return UserCreate(
        full_name="Test",
        email=email,
        password=DEFAULT_PASSWORD,
        role=role,
        team_id=team_id,
    )


async def test_duplicate_email_409(db: AsyncSession) -> None:
    team = await make_team(db, "PHP")
    await user_service.create_user(
        db, _payload("a@example.com", UserRole.team_member, team.id)
    )
    with pytest.raises(HTTPException) as exc:
        await user_service.create_user(
            db, _payload("A@example.com", UserRole.team_member, team.id)
        )
    assert exc.value.status_code == 409


async def test_role_team_consistency(db: AsyncSession) -> None:
    team = await make_team(db, "PHP")
    # super_admin with team → rejected at the schema edge (FR-009)
    with pytest.raises(ValidationError):
        _payload("s@example.com", UserRole.super_admin, team.id)
    # member without team → rejected at the schema edge
    with pytest.raises(ValidationError):
        _payload("m@example.com", UserRole.team_member, None)
    # member with inactive team → passes schema, rejected by service (FR-003)
    inactive = await make_team(db, "QA", active=False)
    with pytest.raises(HTTPException) as exc:
        await user_service.create_user(
            db, _payload("i@example.com", UserRole.team_member, inactive.id)
        )
    assert exc.value.status_code == 422


async def test_last_super_admin_guard(db: AsyncSession) -> None:
    admin = await make_user(db, email="admin@example.com", role=UserRole.super_admin)
    # Deactivate the only admin → 422
    with pytest.raises(HTTPException) as deact:
        await user_service.update_user(
            db, admin.id, UserUpdate(is_active=False)
        )
    assert deact.value.status_code == 422
    # Demote the only admin → 422
    with pytest.raises(HTTPException) as demote:
        await user_service.update_user(
            db, admin.id, UserUpdate(role=UserRole.team_member)
        )
    assert demote.value.status_code == 422


async def test_promoting_member_to_super_admin_with_team_422(db: AsyncSession) -> None:
    team = await make_team(db, "PHP")
    member = await make_user(db, email="m@example.com", role=UserRole.team_member, team_id=team.id)
    with pytest.raises(HTTPException) as exc:
        await user_service.update_user(
            db, member.id, UserUpdate(role=UserRole.super_admin)
        )
    assert exc.value.status_code == 422  # must clear team first (FR-009)


async def test_deactivation_and_reset_delete_sessions(db: AsyncSession) -> None:
    from datetime import UTC, datetime, timedelta

    from app.core.security import generate_session_token, hash_session_token

    team = await make_team(db, "PHP")
    user = await make_user(db, email="m@example.com", role=UserRole.team_member, team_id=team.id)
    expires = datetime.now(UTC).replace(tzinfo=None) + timedelta(days=1)
    for _ in range(2):
        db.add(
            SessionModel(
                user_id=user.id,
                token_hash=hash_session_token(generate_session_token()),
                expires_at=expires,
            )
        )
    await db.commit()

    await user_service.update_user(db, user.id, UserUpdate(is_active=False))
    count = (
        await db.execute(select(func.count()).select_from(SessionModel))
    ).scalar_one()
    assert count == 0  # FR-011

    await user_service.update_user(db, user.id, UserUpdate(is_active=True))
    db.add(
        SessionModel(
            user_id=user.id,
            token_hash=hash_session_token(generate_session_token()),
            expires_at=expires,
        )
    )
    await db.commit()
    await user_service.reset_password(db, user.id, "a-new-password-1")
    count = (
        await db.execute(select(func.count()).select_from(SessionModel))
    ).scalar_one()
    assert count == 0  # FR-020


async def test_list_users_filters(db: AsyncSession) -> None:
    php = await make_team(db, "PHP")
    java = await make_team(db, "Java")
    await make_user(db, email="p1@example.com", team_id=php.id)
    await make_user(db, email="j1@example.com", team_id=java.id)
    await make_user(db, email="p2@example.com", team_id=php.id, active=False)

    active_only = await user_service.list_users(db, team_id=php.id, include_inactive=False)
    assert [u.email for u in active_only] == ["p1@example.com"]

    leaders = await user_service.list_users(db, role=UserRole.team_leader)
    assert leaders == []
