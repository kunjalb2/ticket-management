"""Unit tests for team service rules (T022 — FR-001..FR-005, clarified model)."""

import pytest
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.base import UserRole
from app.schemas.team import TeamCreate, LeaderAssign, TeamUpdate
from app.services import team_service
from tests.helpers import make_team, make_user


async def test_create_team_and_duplicate_name(db: AsyncSession) -> None:
    await team_service.create_team(db, TeamCreate(name="PHP"))
    with pytest.raises(HTTPException) as exc:
        await team_service.create_team(db, TeamCreate(name="php"))
    assert exc.value.status_code == 409


async def test_update_team_name_conflict(db: AsyncSession) -> None:
    await make_team(db, "PHP")
    java = await make_team(db, "Java")
    with pytest.raises(HTTPException) as exc:
        await team_service.update_team(db, java.id, TeamUpdate(name="PHP"))
    assert exc.value.status_code == 409


async def test_add_leader_requires_active_team_leader_role(db: AsyncSession) -> None:
    team = await make_team(db, "PHP")
    member = await make_user(db, email="m@example.com", role=UserRole.team_member)
    inactive = await make_user(
        db, email="i@example.com", role=UserRole.team_leader, active=False
    )
    with pytest.raises(HTTPException) as wrong_role:
        await team_service.add_leader(db, team.id, member.id)
    assert wrong_role.value.status_code == 422
    with pytest.raises(HTTPException) as not_active:
        await team_service.add_leader(db, team.id, inactive.id)
    assert not_active.value.status_code == 422


async def test_multiple_leaders_and_multi_team_leadership(db: AsyncSession) -> None:
    php = await make_team(db, "PHP")
    java = await make_team(db, "Java")
    l1 = await make_user(db, email="l1@example.com", role=UserRole.team_leader)
    l2 = await make_user(db, email="l2@example.com", role=UserRole.team_leader)

    await team_service.add_leader(db, php.id, l1.id)
    await team_service.add_leader(db, php.id, l2.id)  # second leader allowed
    await team_service.add_leader(db, java.id, l1.id)  # same person, second team

    refreshed = await team_service.get_team(db, php.id)
    assert {l.id for l in refreshed.leaders} == {l1.id, l2.id}


async def test_duplicate_leader_409_and_remove(db: AsyncSession) -> None:
    team = await make_team(db, "PHP")
    leader = await make_user(db, email="l@example.com", role=UserRole.team_leader)
    await team_service.add_leader(db, team.id, leader.id)
    with pytest.raises(HTTPException) as exc:
        await team_service.add_leader(db, team.id, leader.id)
    assert exc.value.status_code == 409

    removed = await team_service.remove_leader(db, team.id, leader.id)
    assert removed.leaders == []
    with pytest.raises(HTTPException) as missing:
        await team_service.remove_leader(db, team.id, leader.id)
    assert missing.value.status_code == 404


async def test_inactive_team_blocks_leaders(db: AsyncSession) -> None:
    team = await make_team(db, "PHP")
    leader = await make_user(db, email="l@example.com", role=UserRole.team_leader)
    await team_service.set_active(db, team.id, False)
    with pytest.raises(HTTPException) as exc:
        await team_service.add_leader(db, team.id, leader.id)
    assert exc.value.status_code == 422


async def test_member_count(db: AsyncSession) -> None:
    team = await make_team(db, "PHP")
    for i in range(3):
        await make_user(db, email=f"m{i}@example.com", team_id=team.id)
    assert await team_service.member_count(db, team.id) == 3
    _ = LeaderAssign  # imported for parity with API payloads
