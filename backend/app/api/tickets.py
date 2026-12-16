"""Ticket endpoints — contracts/api.md (feature 003).

Role and per-ticket actor rules are enforced server-side in the service
layer; what the client renders is convenience only.
"""

from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.dependencies import get_current_user, get_db_session
from app.models.ticket import TicketPriority, TicketStatus
from app.models.ticket_history import HistoryEventType
from app.models.user import User
from app.schemas.ticket import (
    AssignRequest,
    RejectRequest,
    StatusChangeRequest,
    TicketCreate,
    TicketHistoryOut,
    TicketOut,
)
from app.schemas.comment import CommentCreate, CommentOut
from app.services import ai_assignment_service
from app.services import comment_service
from app.services import ticket_service
from app.services import triage_service

router = APIRouter(prefix="/api/tickets", tags=["tickets"])

db_dep = Depends(get_db_session)
current_user = Depends(get_current_user)


def _ticket_response(ticket: object) -> TicketOut:
    return TicketOut.model_validate(ticket)


def _enqueue_ai_assignment(
    background_tasks: BackgroundTasks, ticket_id: int
) -> None:
    """Feature 004: after a commit that leaves the ticket OPEN and
    unassigned, the AI assignment runs off the request path (research D4).
    An empty API key disables the flow entirely (research D8) — the response
    and payload are unaffected either way (contracts/api.md)."""
    if get_settings().openai_api_key:
        background_tasks.add_task(
            ai_assignment_service.run_for_ticket, ticket_id
        )


@router.post("", status_code=201)
async def create_ticket(
    data: TicketCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = db_dep,
    current_user: User = current_user,
) -> TicketOut:
    """Any authenticated user may raise a ticket (FR-001, research D10)."""
    ticket = await ticket_service.create_ticket(db, data, current_user)
    if ticket.status is TicketStatus.open:
        _enqueue_ai_assignment(background_tasks, ticket.id)
    # Feature 015 (FR-009/FR-011): when a suggestion strip was displayed for
    # this form session, record the immutable outcome row AFTER the ticket
    # has committed — best-effort, its own transaction; a failure never
    # affects the 201 (research D5).
    if data.triage_suggestion is not None:
        await triage_service.record_outcome(db, ticket, data.triage_suggestion)
    return _ticket_response(ticket)


@router.get("")
async def list_tickets(
    status_filter: Annotated[TicketStatus | None, Query(alias="status")] = None,
    assigned_to: Annotated[int | None, Query()] = None,
    created_by: Annotated[int | None, Query()] = None,
    # Feature 005 (contracts/api.md): search, combinable filters, sorting.
    q: Annotated[str | None, Query()] = None,
    priority: Annotated[TicketPriority | None, Query()] = None,
    category_id: Annotated[int | None, Query()] = None,
    team_id: Annotated[int | None, Query()] = None,
    created_from: Annotated[date | None, Query()] = None,
    created_to: Annotated[date | None, Query()] = None,
    sort: Annotated[
        Literal["priority", "created_at", "updated_at"], Query()
    ] = "created_at",
    order: Annotated[Literal["asc", "desc"], Query()] = "desc",
    db: AsyncSession = db_dep,
    current_user: User = current_user,
) -> list[TicketOut]:
    """Visibility-scoped list with AND-composed search/filters/sort (FR-008,
    FR-009..FR-014). Scoping is applied server-side before any filter."""
    if created_from is not None and created_to is not None and created_from > created_to:
        raise HTTPException(
            status_code=422,
            detail="created_from must not be after created_to",
        )
    tickets = await ticket_service.list_tickets(
        db,
        current_user,
        ticket_status=status_filter,
        assigned_to=assigned_to,
        created_by=created_by,
        q=q,
        priority=priority,
        category_id=category_id,
        team_id=team_id,
        created_from=created_from,
        created_to=created_to,
        sort=sort,
        order=order,
    )
    # Feature 009 (research D3): populate `awaiting_response` for list
    # payloads via ONE batched comments query — identical to the detail
    # endpoint's computation, never N+1.
    flags = await comment_service.awaiting_response_map(db, tickets)
    outs: list[TicketOut] = []
    for t in tickets:
        out = _ticket_response(t)
        out.awaiting_response = flags[t.id]
        outs.append(out)
    return outs


@router.get("/{ticket_id}")
async def get_ticket(
    ticket_id: int,
    db: AsyncSession = db_dep,
    current_user: User = current_user,
) -> TicketOut:
    ticket = await ticket_service.get_ticket(db, current_user, ticket_id)
    out = _ticket_response(ticket)
    # Derived Q&A state (feature 008, FR-014 — research D1: computed, never stored).
    out.awaiting_response = await comment_service.ticket_is_awaiting_response(
        db, ticket
    )
    return out


@router.post("/{ticket_id}/approve")
async def approve_ticket(
    ticket_id: int,
    background_tasks: BackgroundTasks,
    db: AsyncSession = db_dep,
    current_user: User = current_user,
) -> TicketOut:
    """Designated approver only (contracts/api.md, FR-006/FR-008)."""
    ticket = await ticket_service.approve_ticket(db, ticket_id, current_user)
    if ticket.status is TicketStatus.open:
        _enqueue_ai_assignment(background_tasks, ticket.id)
    return _ticket_response(ticket)


@router.post("/{ticket_id}/reject")
async def reject_ticket(
    ticket_id: int,
    data: RejectRequest,
    db: AsyncSession = db_dep,
    current_user: User = current_user,
) -> TicketOut:
    """Designated approver only; reason optional (FR-007)."""
    return _ticket_response(
        await ticket_service.reject_ticket(db, ticket_id, current_user, data)
    )


@router.post("/{ticket_id}/assign")
async def assign_ticket(
    ticket_id: int,
    data: AssignRequest,
    db: AsyncSession = db_dep,
    current_user: User = current_user,
) -> TicketOut:
    """Super Admin / Support Team Leader only (FR-014)."""
    return _ticket_response(
        await ticket_service.assign_ticket(
            db, ticket_id, data.assignee_id, current_user
        )
    )


@router.post("/{ticket_id}/status")
async def change_status(
    ticket_id: int,
    data: StatusChangeRequest,
    db: AsyncSession = db_dep,
    current_user: User = current_user,
) -> TicketOut:
    """Assigned member or Super Admin (FR-019); state-machine refusals come
    back as 409 naming the legal transitions (SC-003)."""
    return _ticket_response(
        await ticket_service.change_status(db, ticket_id, current_user, data)
    )


@router.get("/{ticket_id}/comments")
async def list_ticket_comments(
    ticket_id: int,
    db: AsyncSession = db_dep,
    current_user: User = current_user,
) -> list[CommentOut]:
    """Any user with ticket view access reads the thread, chronological
    (feature 008, FR-001/FR-002/FR-005 — visibility delegated to the
    service, contracts/api.md)."""
    return [
        CommentOut.model_validate(c)
        for c in await comment_service.list_comments(db, current_user, ticket_id)
    ]


@router.post("/{ticket_id}/comments", status_code=201)
async def create_ticket_comment(
    ticket_id: int,
    data: CommentCreate,
    db: AsyncSession = db_dep,
    current_user: User = current_user,
) -> CommentOut:
    """Any role with ticket view access may post (feature 008, FR-001);
    comment + audit entry commit atomically (research D2)."""
    return CommentOut.model_validate(
        await comment_service.post_comment(db, current_user, ticket_id, data)
    )


@router.get("/{ticket_id}/history")
async def get_ticket_history(
    ticket_id: int,
    db: AsyncSession = db_dep,
    current_user: User = current_user,
) -> list[TicketHistoryOut]:
    """Same visibility as detail; chronological (FR-023/FR-024). No route
    exists to modify or remove an entry (FR-022). AI `detail` payloads are
    serialized only to super_admin / the Support Team Leader (FR-016/FR-017
    — server-side filtering, research D6)."""
    entries = await ticket_service.get_history(db, current_user, ticket_id)
    include_detail = await ticket_service.can_view_ai_detail(
        db, current_user
    )
    # Only AI payloads are privileged (FR-016/FR-017); other typed details
    # (e.g. feature 008's CommentedDetail) are visible to every viewer.
    ai_event_types = (
        HistoryEventType.ai_assigned,
        HistoryEventType.ai_fallback,
    )
    out: list[TicketHistoryOut] = []
    for entry in entries:
        item = TicketHistoryOut.model_validate(entry)
        if not include_detail and entry.event_type in ai_event_types:
            item.detail = None
        out.append(item)
    return out
