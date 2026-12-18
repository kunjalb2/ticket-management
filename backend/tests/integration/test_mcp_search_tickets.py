"""US2 integration tests: the `search_tickets` MCP tool (feature 017).

Filters, free-text + exact-id query semantics, hard cap at 50 with a
truncation signal, scope always applied first, structured invalid_input on
bad enum values (never silently ignored).
"""

from sqlalchemy.ext.asyncio import AsyncSession

from mcp_server.identity import IdentityGuard
from tests.conftest import make_ticket


class TestSearchFiltersAndQuery:
    async def test_status_and_priority_filters_return_only_matching(
        self, db: AsyncSession, ticket_env
    ) -> None:
        from mcp_server import tools

        env = ticket_env
        high = await make_ticket(
            db, env.member_a, env.category_open, priority="high",
            description="High-priority open printer fire",
        )
        await make_ticket(
            db, env.member_a, env.category_open, priority="low",
            description="Low-priority mouse battery",
        )
        await make_ticket(
            db, env.member_a, env.category_approval, priority="high",
            description="High-priority pending approval request",
        )

        result = await tools.search_tickets(
            db, IdentityGuard(user=env.member_a), status="open", priority="high"
        )
        assert result.status == "ok"
        ids = [item.id for item in result.results]
        assert ids == [high.id]
        assert result.total_visible_matches == 1
        assert result.truncated is False

    async def test_query_matches_description_ilike_and_exact_id(
        self, db: AsyncSession, ticket_env
    ) -> None:
        from mcp_server import tools

        env = ticket_env
        by_text = await make_ticket(
            db, env.member_a, env.category_open,
            description="Kerberos handshake fails on VPN",
        )
        by_id = await make_ticket(
            db, env.member_a, env.category_open,
            description="Totally unrelated wording",
        )

        text_hit = await tools.search_tickets(
            db, IdentityGuard(user=env.member_a), query="kerberos"
        )
        assert [item.id for item in text_hit.results] == [by_text.id]

        id_hit = await tools.search_tickets(
            db, IdentityGuard(user=env.member_a), query=str(by_id.id)
        )
        assert [item.id for item in id_hit.results] == [by_id.id]

    async def test_results_never_leave_identity_scope(
        self, db: AsyncSession, ticket_env
    ) -> None:
        from mcp_server import tools

        env = ticket_env
        visible = await make_ticket(db, env.requester, env.category_open)
        hidden = await make_ticket(db, env.member_a, env.category_open)

        result = await tools.search_tickets(
            db, IdentityGuard(user=env.requester)
        )
        assert result.status == "ok"
        ids = [item.id for item in result.results]
        assert visible.id in ids
        assert hidden.id not in ids

    async def test_no_matches_is_ok_with_empty_list(
        self, db: AsyncSession, ticket_env
    ) -> None:
        from mcp_server import tools

        env = ticket_env
        result = await tools.search_tickets(
            db, IdentityGuard(user=env.requester), query="zzz-no-such-thing"
        )
        assert result.status == "ok"
        assert result.results == []
        assert result.total_visible_matches == 0
        assert result.truncated is False


class TestLimitAndTruncation:
    async def test_default_cap_20_clamp_50_and_truncation_flag(
        self, db: AsyncSession, ticket_env
    ) -> None:
        """51 visible matches: default limit returns 20 + truncated;
        limit=100 is clamped to 50, never rejected."""
        from mcp_server import tools

        env = ticket_env
        for i in range(51):
            await make_ticket(
                db, env.member_a, env.category_open,
                description=f"bulk seed ticket number {i}",
            )

        default = await tools.search_tickets(
            db, IdentityGuard(user=env.member_a), query="bulk seed"
        )
        assert default.status == "ok"
        assert len(default.results) == 20
        assert default.total_visible_matches == 51
        assert default.truncated is True

        clamped = await tools.search_tickets(
            db, IdentityGuard(user=env.member_a), query="bulk seed", limit=100
        )
        assert clamped.status == "ok"
        assert len(clamped.results) == 50
        assert clamped.total_visible_matches == 51
        assert clamped.truncated is True

        excerpt = clamped.results[0].description_excerpt
        assert len(excerpt) <= 200


class TestInvalidEnums:
    async def test_invalid_status_and_priority_are_invalid_input(
        self, db: AsyncSession, ticket_env
    ) -> None:
        from mcp_server import tools

        env = ticket_env
        bad_status = await tools.search_tickets(
            db, IdentityGuard(user=env.member_a), status="archived"
        )
        assert bad_status.status == "invalid_input"
        assert bad_status.error_detail is not None

        bad_priority = await tools.search_tickets(
            db, IdentityGuard(user=env.member_a), priority="urgent"
        )
        assert bad_priority.status == "invalid_input"
        assert bad_priority.error_detail is not None
