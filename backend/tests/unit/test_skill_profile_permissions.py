"""Unit tests for skill profile permission rules (feature 007 — US2)."""

import pytest
from unittest.mock import AsyncMock, MagicMock

from app.models.base import UserRole
from app.models.team_leader import TeamLeader
from app.models.user import User
from app.services.skill_profile_service import can_manage_skills


@pytest.mark.asyncio
async def test_self_can_always_manage_skills() -> None:
    user = User(id=10, role=UserRole.team_member, team_id=1)
    db = AsyncMock()
    assert await can_manage_skills(actor=user, target_user=user, db=db) is True


@pytest.mark.asyncio
async def test_super_admin_can_manage_any_user() -> None:
    admin = User(id=1, role=UserRole.super_admin, team_id=None)
    user = User(id=20, role=UserRole.team_member, team_id=2)
    db = AsyncMock()
    assert await can_manage_skills(actor=admin, target_user=user, db=db) is True


@pytest.mark.asyncio
async def test_team_leader_can_manage_own_team_member() -> None:
    leader = User(id=5, role=UserRole.team_leader, team_id=2)
    member = User(id=20, role=UserRole.team_member, team_id=2)

    db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = TeamLeader(team_id=2, user_id=5)
    db.execute.return_value = mock_result

    assert await can_manage_skills(actor=leader, target_user=member, db=db) is True


@pytest.mark.asyncio
async def test_team_leader_cannot_manage_other_team_member() -> None:
    leader = User(id=5, role=UserRole.team_leader, team_id=2)
    other_member = User(id=30, role=UserRole.team_member, team_id=3)

    db = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None  # leader does not lead team 3
    db.execute.return_value = mock_result

    assert await can_manage_skills(actor=leader, target_user=other_member, db=db) is False


@pytest.mark.asyncio
async def test_standard_member_cannot_manage_another_member() -> None:
    member1 = User(id=11, role=UserRole.team_member, team_id=2)
    member2 = User(id=12, role=UserRole.team_member, team_id=2)

    db = AsyncMock()
    assert await can_manage_skills(actor=member1, target_user=member2, db=db) is False
