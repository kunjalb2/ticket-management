"""Identity resolution and the fail-closed guard (feature 017, research D2).

The server binds to exactly ONE identity: the email configured via
`MCP_USER_EMAIL` (Settings, feature-010 discipline). The email is resolved
to an active `User` row once at startup; anything else — empty setting,
unknown email, inactive user — yields an unavailable guard and every tool
answers `unavailable` without touching the database (fail closed).
"""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.models.user import User


class IdentityUnavailableError(Exception):
    """Raised by `IdentityGuard.require_identity()` when no usable identity
    exists — tools map this to the structured `unavailable` outcome."""


@dataclass(frozen=True)
class IdentityGuard:
    """Resolved-at-startup identity snapshot; immutable after resolution."""

    user: User | None
    unavailable_reason: str | None = None

    def require_identity(self) -> User:
        """The configured User, or the typed unavailable failure."""
        if self.user is None:
            raise IdentityUnavailableError(
                self.unavailable_reason or "MCP identity is unavailable"
            )
        return self.user


async def resolve_identity(email: str, db: AsyncSession) -> IdentityGuard:
    """Resolve `email` to an active User within the given session.

    The empty-email short-circuit runs BEFORE any query is built — fail
    closed with zero data access. Kept session-injected (not reading
    settings globals here) so unit tests can drive it directly.
    """
    if not email.strip():
        return IdentityGuard(
            user=None, unavailable_reason="MCP_USER_EMAIL is not configured"
        )
    result = await db.execute(
        select(User).where(User.email == email.strip())
    )
    user = result.scalar_one_or_none()
    if user is None:
        return IdentityGuard(
            user=None, unavailable_reason="No user matches MCP_USER_EMAIL"
        )
    if not user.is_active:
        return IdentityGuard(
            user=None, unavailable_reason="The configured MCP user is inactive"
        )
    return IdentityGuard(user=user)


_guard: IdentityGuard | None = None


async def get_identity_guard() -> IdentityGuard:
    """Resolve once per process at first use (startup semantics)."""
    global _guard
    if _guard is None:
        factory = get_session_factory()
        async with factory() as session:
            _guard = await resolve_identity(get_settings().mcp_user_email, session)
    return _guard


def reset_identity_guard() -> None:
    """Test seam — clears the cached startup resolution."""
    global _guard
    _guard = None
