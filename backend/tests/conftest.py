"""Shared fixtures: throwaway MySQL test DB, per-test rollback, API client."""

from collections.abc import AsyncGenerator
from pathlib import Path
from types import SimpleNamespace

import pytest
from dotenv import load_dotenv
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

# Feature 010: test configuration comes from the committed .env.testing
# (contracts/test-env.md). override=False keeps the FR-008 precedence —
# real environment variables win — so a developer's personal backend/.env
# can never leak settings into a test run: values applied here become env
# vars, which pydantic-settings reads ahead of any .env file.
#
# This MUST run before any `app.*` import: importing app.main executes
# module-level `create_app()`, whose startup `get_settings()` call caches
# the settings singleton — after that point .env.testing values could no
# longer win (bug found by feature 015's outcome-recording tests: the
# personal OPENAI_API_KEY leaked into the test process and fired the
# background AI-assignment task against the dev DB).
load_dotenv(Path(__file__).resolve().parents[1] / ".env.testing", override=False)

import app.models  # noqa: F401 — register all tables on Base.metadata
from app.core.config import get_settings
from app.core.database import Base
from app.core.dependencies import get_db_session
from app.main import create_app
from app.models.category import Category
from tests.helpers import DEFAULT_PASSWORD, make_leader, make_team, make_user

settings = get_settings()
TEST_DB_URL = settings.test_database_url


@pytest.fixture(scope="session")
async def test_engine():
    # Create the throwaway test database if it does not exist.
    admin_url = TEST_DB_URL.rsplit("/", 1)[0] + "/"
    admin_engine = create_async_engine(admin_url, isolation_level="AUTOCOMMIT")
    async with admin_engine.connect() as conn:
        await conn.execute(text(f"CREATE DATABASE IF NOT EXISTS {TEST_DB_URL.rsplit('/', 1)[1]}"))
    await admin_engine.dispose()

    engine = create_async_engine(TEST_DB_URL)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest.fixture
async def db(test_engine) -> AsyncGenerator[AsyncSession, None]:
    """Session bound to a connection-level transaction rolled back per test."""
    async with test_engine.connect() as conn:
        tx = await conn.begin()
        factory = async_sessionmaker(
            bind=conn, expire_on_commit=False, join_transaction_mode="create_savepoint"
        )
        session = factory()
        yield session
        await session.close()
        await tx.rollback()


@pytest.fixture
async def client(db: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    app = create_app()

    # Routers depend on get_db_session — override THAT (not get_db), with a
    # real async generator function so FastAPI unwraps it correctly.
    async def override_get_db_session() -> AsyncGenerator[AsyncSession, None]:
        yield db

    app.dependency_overrides[get_db_session] = override_get_db_session

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def make_ticket(
    db: AsyncSession,
    creator,
    category: Category,
    description: str = "Something is broken",
    priority: str = "medium",
):
    """Create a ticket via the service layer for test setup (T002)."""
    from pydantic import TypeAdapter

    from app.schemas.ticket import TicketCreate
    from app.services import ticket_service

    data = TypeAdapter(TicketCreate).validate_python(
        {
            "category_id": category.id,
            "description": description,
            "priority": priority,
        }
    )
    return await ticket_service.create_ticket(db, data, creator)


@pytest.fixture
async def ticket_env(db: AsyncSession) -> SimpleNamespace:
    """The full ticket-lifecycle cast (T002): Support team with designated
    approver + members A/B, a non-Support team with its own leader and a
    requester, a super admin, and one category per needs_approval flag."""
    support = await make_team(db, name="Support")
    operations = await make_team(db, name="Operations")

    admin = await make_user(db, email="admin@example.com", role="super_admin")
    leader = await make_leader(db, support.id, email="support.leader@example.com")
    other_leader = await make_leader(
        db, operations.id, email="ops.leader@example.com"
    )
    member_a = await make_user(
        db, email="member.a@example.com", team_id=support.id
    )
    member_b = await make_user(
        db, email="member.b@example.com", team_id=support.id
    )
    requester = await make_user(
        db, email="requester@example.com", team_id=operations.id
    )

    category_approval = Category(
        name="Access Request", needs_approval=True, is_active=True
    )
    category_open = Category(
        name="Infra Issue", needs_approval=False, is_active=True
    )
    db.add_all([category_approval, category_open])
    await db.flush()

    return SimpleNamespace(
        support=support,
        operations=operations,
        admin=admin,
        leader=leader,
        other_leader=other_leader,
        member_a=member_a,
        member_b=member_b,
        requester=requester,
        category_approval=category_approval,
        category_open=category_open,
    )


async def login_as(client: AsyncClient, db: AsyncSession, user) -> None:
    """Sign the client in as the given user (session cookie)."""
    await db.commit()
    response = await client.post(
        "/api/auth/login",
        json={"email": user.email, "password": DEFAULT_PASSWORD},
    )
    assert response.status_code == 200, response.text


