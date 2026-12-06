"""Test data factories shared by unit and integration suites."""

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models.base import UserRole
from app.models.team import Team
from app.models.team_leader import TeamLeader
from app.models.user import User

DEFAULT_PASSWORD = "password123"


async def make_team(
    db: AsyncSession, name: str = "PHP", active: bool = True
) -> Team:
    team = Team(name=name, description=None, is_active=active)
    db.add(team)
    await db.flush()
    return team


async def make_user(
    db: AsyncSession,
    email: str = "user@example.com",
    role: UserRole | str = UserRole.team_member,
    team_id: int | None = None,
    active: bool = True,
    password: str = DEFAULT_PASSWORD,
) -> User:
    user = User(
        full_name=email.split("@")[0],
        email=email,
        password_hash=hash_password(password),
        role=UserRole(role),
        team_id=team_id,
        is_active=active,
    )
    db.add(user)
    await db.flush()
    return user


async def make_leader(db: AsyncSession, team_id: int, email: str) -> User:
    user = await make_user(db, email=email, role=UserRole.team_leader, team_id=team_id)
    db.add(TeamLeader(team_id=team_id, user_id=user.id))
    await db.flush()
    return user


async def login(client: AsyncClient, email: str, password: str = DEFAULT_PASSWORD) -> object:
    return await client.post(
        "/api/auth/login", json={"email": email, "password": password}
    )
