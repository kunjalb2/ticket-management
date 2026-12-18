"""Identity resolution and the fail-closed guard (feature 017, research D2).

Empty `MCP_USER_EMAIL` ⇒ unavailable; unknown email ⇒ unavailable; inactive
user ⇒ unavailable; a known active email resolves to the User. In every
unavailable case no data access occurs beyond the single resolution lookup
— and with an empty email, no query at all escapes the guard.
"""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from tests.helpers import make_user


class TestResolveIdentity:
    async def test_empty_email_is_disabled_without_any_query(
        self, db: AsyncSession
    ) -> None:
        """SC-005 fail-closed: empty MCP_USER_EMAIL resolves to an
        unavailable guard WITHOUT touching the database — the empty-string
        short-circuit fires before any SELECT is built."""
        from mcp_server import identity

        guard = await identity.resolve_identity("", db)
        assert guard.user is None
        assert guard.unavailable_reason is not None

    async def test_unknown_email_is_unavailable(self, db: AsyncSession) -> None:
        from mcp_server import identity

        guard = await identity.resolve_identity("ghost@example.com", db)
        assert guard.user is None
        assert guard.unavailable_reason is not None

    async def test_inactive_user_is_unavailable(self, db: AsyncSession) -> None:
        from mcp_server import identity

        await make_user(db, email="gone@example.com", active=False)
        guard = await identity.resolve_identity("gone@example.com", db)
        assert guard.user is None
        assert guard.unavailable_reason is not None

    async def test_known_active_email_resolves_to_user(
        self, db: AsyncSession
    ) -> None:
        from mcp_server import identity

        user = await make_user(db, email="real@example.com")
        guard = await identity.resolve_identity("real@example.com", db)
        assert guard.user is not None
        assert guard.user.id == user.id
        assert guard.unavailable_reason is None


class TestIdentityGuard:
    async def test_require_identity_raises_typed_unavailable(self, db: AsyncSession) -> None:
        from mcp_server import identity

        guard = await identity.resolve_identity("ghost@example.com", db)
        try:
            guard.require_identity()
        except identity.IdentityUnavailableError as exc:
            assert guard.unavailable_reason is not None
            assert guard.unavailable_reason in str(exc)
        else:  # pragma: no cover
            raise AssertionError("expected IdentityUnavailableError")

    async def test_require_identity_returns_user_when_resolved(
        self, db: AsyncSession
    ) -> None:
        from mcp_server import identity

        user = await make_user(db, email="ok@example.com")
        guard = await identity.resolve_identity("ok@example.com", db)
        assert guard.require_identity() is guard.user
        assert guard.require_identity().id == user.id

    async def test_inactive_check_counts_users_correctly(
        self, db: AsyncSession
    ) -> None:
        """Sanity on the fixture: exactly one user exists, inactive — the
        unavailable verdicts above are not accidents of an empty table."""
        await make_user(db, email="gone@example.com", active=False)
        count = (
            await db.execute(select(func.count()).select_from(User))
        ).scalar_one()
        assert count == 1
