"""US1 integration tests: the `get_ticket` MCP tool (feature 017).

Tools are tested directly against the db session fixture — no stdio, no
server spawn. Out-of-scope and nonexistent ids must yield IDENTICAL
`not_found` envelopes (FR-002, no existence leak).
"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ticket import Ticket
from app.schemas.comment import CommentCreate
from app.services import comment_service, ticket_service
from tests.conftest import make_ticket


class TestGetTicketVisible:
    async def test_visible_ticket_returns_full_picture(
        self, db: AsyncSession, ticket_env
    ) -> None:
        from mcp_server import tools

        env = ticket_env
        ticket = await make_ticket(
            db, env.member_a, env.category_open, description="Printer on fire"
        )
        await ticket_service.assign_ticket(
            db, ticket.id, env.member_b.id, env.leader
        )
        await comment_service.post_comment(
            db, env.member_a, ticket.id,
            CommentCreate(body="Still blocked, any update?", is_question=True),
        )

        from mcp_server.identity import IdentityGuard

        result = await tools.get_ticket(db, IdentityGuard(user=env.member_b), ticket.id)

        assert result.status == "ok"
        assert result.error_detail is None
        assert result.ticket is not None
        assert result.ticket.id == ticket.id
        assert result.ticket.description == "Printer on fire"
        assert result.ticket.status == ticket.status
        assert result.ticket.priority == ticket.priority
        assert result.ticket.creator == env.member_a.full_name
        assert result.ticket.assignee == env.member_b.full_name
        # Computed, never stored — must match comment_service's verdict.
        comments = await comment_service.list_comments(db, env.member_b, ticket.id)
        assert result.ticket.awaiting_response == (
            comment_service.compute_awaiting_response(comments, ticket)
        )
        assert result.ticket.awaiting_response is True
        # Comment thread serialized with author names.
        assert len(result.comments) == 1
        assert result.comments[0].author == env.member_a.full_name
        assert result.comments[0].is_question is True
        # History contains at least the created + assigned events.
        event_types = [entry.event_type for entry in result.history]
        assert "created" in event_types
        assert "assigned" in event_types


class TestNotFoundIndistinguishability:
    async def test_out_of_scope_ticket_is_not_found(
        self, db: AsyncSession, ticket_env
    ) -> None:
        from mcp_server import tools
        from mcp_server.identity import IdentityGuard

        env = ticket_env
        ticket = await make_ticket(db, env.member_a, env.category_open)

        # Operations requester cannot see a Support member's ticket.
        result = await tools.get_ticket(db, IdentityGuard(user=env.requester), ticket.id)
        assert result.status == "not_found"

    async def test_nonexistent_ticket_envelope_identical_to_out_of_scope(
        self, db: AsyncSession, ticket_env
    ) -> None:
        """FR-002: both error payloads must be byte-equal — no existence
        leak to a conversational client."""
        from mcp_server import tools
        from mcp_server.identity import IdentityGuard

        env = ticket_env
        ticket = await make_ticket(db, env.member_a, env.category_open)

        out_of_scope = await tools.get_ticket(
            db, IdentityGuard(user=env.requester), ticket.id
        )
        missing = await tools.get_ticket(
            db, IdentityGuard(user=env.requester), 999999
        )
        assert missing.status == "not_found"
        assert out_of_scope.model_dump() == missing.model_dump()


class TestEmptyCollections:
    async def test_ticket_without_comments_or_history_returns_empty_lists(
        self, db: AsyncSession, ticket_env
    ) -> None:
        """A raw row with no `created` history event (bypasses the service)
        must yield empty collections, not errors."""
        from mcp_server import tools
        from mcp_server.identity import IdentityGuard

        env = ticket_env
        raw = Ticket(
            category_id=env.category_open.id,
            description="raw row, no history",
            priority="low",
            status="open",
            created_by=env.member_a.id,
        )
        db.add(raw)
        await db.flush()

        result = await tools.get_ticket(db, IdentityGuard(user=env.member_a), raw.id)
        assert result.status == "ok"
        assert result.comments == []
        assert result.history == []
        assert result.ticket is not None
        assert result.ticket.awaiting_response is False
