"""US4 integration tests: the `create_ticket` MCP tool (feature 017).

The parity criterion (SC-003): the tool's write is byte-identical to a UI
submission through `ticket_service.create_ticket` — same initial status per
the category's needs-approval flag, same single `created` history row, no
other table deltas. Failures are structured `invalid_input` with zero rows.
"""

from pydantic import TypeAdapter
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ticket import Ticket
from app.models.ticket_history import TicketHistory
from app.schemas.ticket import TicketCreate
from mcp_server.identity import IdentityGuard


def _created_payload(history_rows: list[TicketHistory]) -> list[dict]:
    """Event shape of `created` rows, minus identity columns (id, ticket_id,
    timestamps differ between the two tickets by construction)."""
    return [
        {
            "event_type": row.event_type,
            "actor_id": row.actor_id,
            "from_status": row.from_status,
            "to_status": row.to_status,
            "reason": row.reason,
            "detail": row.detail,
        }
        for row in history_rows
        if row.event_type == "created"
    ]


async def _count(db: AsyncSession, model: type) -> int:
    return (
        await db.execute(select(func.count()).select_from(model))
    ).scalar_one()


class TestCreateParity:
    async def test_tool_creation_matches_service_creation_exactly(
        self, db: AsyncSession, ticket_env
    ) -> None:
        """SC-003: same payload + actor via tool and via service ⇒ identical
        resulting state."""
        from mcp_server import tools

        env = ticket_env
        description = "Parity probe ticket about the build server"
        priority = "low"

        via_tool = await tools.create_ticket(
            db, IdentityGuard(user=env.member_a),
            description=description, category="Infra Issue", priority=priority,
        )
        assert via_tool.status == "ok"
        assert via_tool.ticket_id is not None
        assert via_tool.initial_status == "open"

        data = TypeAdapter(TicketCreate).validate_python(
            {
                "category_id": env.category_open.id,
                "description": description,
                "priority": priority,
            }
        )
        from app.services import ticket_service

        via_service = await ticket_service.create_ticket(db, data, env.member_a)

        tool_ticket = await db.get(Ticket, via_tool.ticket_id)
        assert tool_ticket is not None
        assert tool_ticket.status == via_service.status == "open"
        assert tool_ticket.priority == via_service.priority
        assert tool_ticket.description == via_service.description
        assert tool_ticket.created_by == via_service.created_by
        assert tool_ticket.category_id == via_service.category_id

        tool_rows = (
            (
                await db.execute(
                    select(TicketHistory).where(
                        TicketHistory.ticket_id == via_tool.ticket_id
                    )
                )
            )
            .scalars()
            .all()
        )
        service_rows = (
            (
                await db.execute(
                    select(TicketHistory).where(
                        TicketHistory.ticket_id == via_service.id
                    )
                )
            )
            .scalars()
            .all()
        )
        assert _created_payload(list(tool_rows)) == _created_payload(list(service_rows))
        # Exactly one history row each — no other table deltas.
        assert len(tool_rows) == 1
        assert len(service_rows) == 1

    async def test_approval_category_yields_pending_approval(
        self, db: AsyncSession, ticket_env
    ) -> None:
        from mcp_server import tools

        env = ticket_env
        result = await tools.create_ticket(
            db, IdentityGuard(user=env.member_a),
            description="Access request via assistant",
            category="Access Request", priority="medium",
        )
        assert result.status == "ok"
        assert result.initial_status == "pending_approval"


class TestCategoryResolution:
    async def test_category_name_resolved_case_and_whitespace_insensitively(
        self, db: AsyncSession, ticket_env
    ) -> None:
        from mcp_server import tools

        env = ticket_env
        result = await tools.create_ticket(
            db, IdentityGuard(user=env.member_a),
            description="Case-insensitive category probe",
            category="  infra issue  ", priority="low",
        )
        assert result.status == "ok"
        ticket = await db.get(Ticket, result.ticket_id)
        assert ticket is not None
        assert ticket.category_id == env.category_open.id

    async def test_unknown_category_is_invalid_input_with_zero_rows(
        self, db: AsyncSession, ticket_env
    ) -> None:
        from mcp_server import tools

        env = ticket_env
        before_tickets = await _count(db, Ticket)
        result = await tools.create_ticket(
            db, IdentityGuard(user=env.member_a),
            description="Never lands", category="Bugszz", priority="low",
        )
        assert result.status == "invalid_input"
        assert result.error_detail is not None
        assert "Bugszz" in result.error_detail
        assert await _count(db, Ticket) == before_tickets

    async def test_inactive_category_is_invalid_input_with_zero_rows(
        self, db: AsyncSession, ticket_env
    ) -> None:
        from app.models.category import Category
        from mcp_server import tools

        env = ticket_env
        retired = Category(
            name="Legacy Process", needs_approval=False, is_active=False
        )
        db.add(retired)
        await db.flush()

        before_tickets = await _count(db, Ticket)
        result = await tools.create_ticket(
            db, IdentityGuard(user=env.member_a),
            description="Never lands either", category="Legacy Process",
            priority="low",
        )
        assert result.status == "invalid_input"
        assert result.error_detail is not None
        assert await _count(db, Ticket) == before_tickets


class TestDescriptionBounds:
    async def test_blank_description_is_invalid_input(
        self, db: AsyncSession, ticket_env
    ) -> None:
        from mcp_server import tools

        env = ticket_env
        result = await tools.create_ticket(
            db, IdentityGuard(user=env.member_a),
            description="   ", category="Infra Issue", priority="low",
        )
        assert result.status == "invalid_input"

    async def test_overlong_description_is_invalid_input(
        self, db: AsyncSession, ticket_env
    ) -> None:
        from mcp_server import tools

        env = ticket_env
        result = await tools.create_ticket(
            db, IdentityGuard(user=env.member_a),
            description="x" * 2001, category="Infra Issue", priority="low",
        )
        assert result.status == "invalid_input"
        assert result.error_detail is not None


class TestAtomicity:
    async def test_invalid_priority_is_invalid_input_and_no_partial_state(
        self, db: AsyncSession, ticket_env
    ) -> None:
        """A rejected call writes nothing anywhere — single atomic
        transaction, no partial rows."""
        from mcp_server import tools

        env = ticket_env
        before_tickets = await _count(db, Ticket)
        before_history = await _count(db, TicketHistory)
        result = await tools.create_ticket(
            db, IdentityGuard(user=env.member_a),
            description="Bad priority probe", category="Infra Issue",
            priority="urgent",
        )
        assert result.status == "invalid_input"
        assert await _count(db, Ticket) == before_tickets
        assert await _count(db, TicketHistory) == before_history
