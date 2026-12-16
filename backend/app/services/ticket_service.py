"""Ticket lifecycle service (feature 003, contracts/api.md).

Single readable path: router → these functions → Ticket/TicketHistory
models. Every mutating operation takes `SELECT … FOR UPDATE` on the ticket
row and re-validates inside the lock (research D4). History is append-only
by construction: rows enter only through `_add_history`, and no update or
delete path exists anywhere in this module (FR-022, research D2).
"""

import enum
from datetime import date, datetime, time
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import case, or_, select
from sqlalchemy.sql.elements import ColumnElement
from sqlalchemy.sql.selectable import Select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.base import UserRole
from app.models.escalation import (
    EscalationDecisionRecord,
    EvaluationLayer as EscalationEvaluationLayer,
    RiskReason as EscalationRiskReason,
)
from app.models.team import Team
from app.models.team_leader import TeamLeader
from app.models.ticket import Ticket, TicketPriority, TicketStatus
from app.models.ticket_history import HistoryEventType, TicketHistory
from app.models.user import User
from app.schemas.ai_recommendation import (
    AiFallbackDetail,
    AiInputsSummary,
    AiRecommendationDetail,
    RecommendationResponse,
)
from app.schemas.escalation import EscalationApplyRequest
from app.schemas.ticket import (
    StatusChangeDetail,
    TicketCreate,
    RejectRequest,
    StatusChangeRequest,
)
from app.services import category_service
from app.services import notification_service
from app.services import ticket_state_machine
from app.services.skill_profile_service import SUPPORT_TEAM_NAME


async def _is_support_leader(db: AsyncSession, user: User) -> bool:
    """A team_leader currently leading the team named "Support"
    (case-insensitive) — the designated approver (research D1). Query-based
    so it never triggers a lazy load on a partially-loaded User."""
    if user.role != UserRole.team_leader:
        return False
    result = await db.execute(
        select(TeamLeader)
        .join(Team, Team.id == TeamLeader.team_id)
        .where(TeamLeader.user_id == user.id, Team.name.ilike(SUPPORT_TEAM_NAME))
    )
    return result.scalar_one_or_none() is not None


async def _can_see_ticket(db: AsyncSession, user: User, ticket: Ticket) -> bool:
    """Visibility rule: super admin and the Support Team Leader see all tickets;
    a regular team leader additionally sees tickets created by or assigned to
    members of teams they lead; everyone else only tickets created or assigned to them."""
    if user.role == UserRole.super_admin:
        return True
    if await _is_support_leader(db, user):
        return True
    if user.role == UserRole.team_leader:
        if ticket.created_by == user.id or ticket.assigned_to == user.id:
            return True
        member_ids = await led_team_member_ids(db, user)
        return (
            ticket.created_by in member_ids
            or (ticket.assigned_to is not None and ticket.assigned_to in member_ids)
        )
    return ticket.created_by == user.id or ticket.assigned_to == user.id


async def led_team_member_ids(db: AsyncSession, user: User) -> set[int]:
    """IDs of the members of every team the user leads (feature 005, D2)."""
    result = await db.execute(
        select(User.id)
        .join(TeamLeader, TeamLeader.team_id == User.team_id)
        .where(TeamLeader.user_id == user.id)
    )
    return set(result.scalars().all())


async def apply_scope(
    db: AsyncSession, stmt: Select[Ticket], viewer: User
) -> Select[Ticket]:
    """Visibility scope applied BEFORE any filter/sort (data-model.md,
    research D2): super admin and the Support Team Leader see all tickets;
    a regular team_leader additionally sees tickets raised by members of
    teams they lead; a team_member sees created-or-assigned (003 rule,
    unchanged). Additive only — no 003-visible ticket is ever narrowed."""
    if viewer.role == UserRole.super_admin:
        return stmt
    if await _is_support_leader(db, viewer):
        return stmt
    if viewer.role == UserRole.team_leader:
        member_ids = await led_team_member_ids(db, viewer)
        return stmt.where(
            or_(
                Ticket.created_by == viewer.id,
                Ticket.assigned_to == viewer.id,
                Ticket.created_by.in_(member_ids),
                Ticket.assigned_to.in_(member_ids),
            )
        )
    return stmt.where(
        (Ticket.created_by == viewer.id) | (Ticket.assigned_to == viewer.id)
    )


def _add_history(
    db: AsyncSession,
    ticket_id: int,
    event_type: HistoryEventType,
    actor: User | None,
    **fields: object,
) -> None:
    """The single append path for history rows (research D2) — called inside
    the same transaction as the action it records. `actor` is None only for
    AI events (ai_assigned/ai_fallback, feature 004); every human action
    passes a User."""
    db.add(
        TicketHistory(
            ticket_id=ticket_id,
            event_type=event_type,
            actor_id=actor.id if actor is not None else None,
            **fields,
        )
    )


async def create_ticket(
    db: AsyncSession, data: TicketCreate, creator: User
) -> Ticket:
    category = await category_service.get_category(db, data.category_id)
    if not category.is_active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This category is deactivated",
        )
    initial_status = (
        TicketStatus.pending_approval
        if category.needs_approval
        else TicketStatus.open
    )
    ticket = Ticket(
        category_id=category.id,
        description=data.description,
        priority=data.priority,
        status=initial_status,
        created_by=creator.id,
    )
    db.add(ticket)
    await db.flush()
    _add_history(
        db, ticket.id, HistoryEventType.created, creator,
        to_status=initial_status,
    )
    await db.commit()
    await db.refresh(ticket)
    return ticket


async def get_ticket(
    db: AsyncSession, viewer: User, ticket_id: int
) -> Ticket:
    result = await db.execute(
        select(Ticket).where(Ticket.id == ticket_id)
    )
    ticket = result.scalar_one_or_none()
    if ticket is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found"
        )
    if not await _can_see_ticket(db, viewer, ticket):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to view this ticket",
        )
    return ticket


async def list_tickets(
    db: AsyncSession,
    viewer: User,
    ticket_status: TicketStatus | None = None,
    assigned_to: int | None = None,
    created_by: int | None = None,
    q: str | None = None,
    priority: TicketPriority | None = None,
    category_id: int | None = None,
    team_id: int | None = None,
    created_from: date | None = None,
    created_to: date | None = None,
    sort: str = "created_at",
    order: str = "desc",
) -> list[Ticket]:
    """Scoped list with AND-composed search/filters applied AFTER scoping
    (FR-008/FR-011), severity-aware priority sort (research D4), and
    deterministic tie-breaks (created_at, id). No pagination (research D8)."""
    stmt = select(Ticket)
    stmt = await apply_scope(db, stmt, viewer)

    if q is not None and q.strip():
        term = q.strip()
        condition: ColumnElement[bool] = Ticket.description.ilike(f"%{term}%")
        try:
            condition = or_(condition, Ticket.id == int(term))
        except ValueError:
            pass
        stmt = stmt.where(condition)
    if ticket_status is not None:
        stmt = stmt.where(Ticket.status == ticket_status)
    if priority is not None:
        stmt = stmt.where(Ticket.priority == priority)
    if category_id is not None:
        stmt = stmt.where(Ticket.category_id == category_id)
    if assigned_to is not None:
        stmt = stmt.where(Ticket.assigned_to == assigned_to)
    if created_by is not None:
        stmt = stmt.where(Ticket.created_by == created_by)
    if team_id is not None:
        # Filter by the creator's team — an out-of-scope team simply yields
        # zero rows inside the caller's scope (never widens, FR-008).
        stmt = stmt.where(
            Ticket.created_by.in_(
                select(User.id).where(User.team_id == team_id)
            )
        )
    if created_from is not None:
        stmt = stmt.where(
            Ticket.created_at
            >= datetime.combine(created_from, time.min)
        )
    if created_to is not None:
        stmt = stmt.where(
            Ticket.created_at <= datetime.combine(created_to, time.max)
        )

    stmt = stmt.order_by(*_order_clause(sort, order))
    result = await db.execute(stmt)
    return list(result.scalars().all())


def _order_clause(sort: str, order: str) -> tuple[Any, ...]:
    """Severity rank CASE for the priority sort (research D4 — never rely on
    enum index order); deterministic tie-break per contract: created_at
    DESC, id DESC, or created_at ASC, id DESC within an asc sort.

    `Any` in the return: SQLAlchemy order-by elements (UnaryExpression over
    varying inner types) share no precise common type — the boundary is the
    ORM's order_by, which accepts ColumnElement[Any]."""
    descending = order != "asc"
    id_break = Ticket.id.desc()
    created_break = Ticket.created_at.desc() if descending else Ticket.created_at.asc()
    if sort == "priority":
        rank = case(
            {
                TicketPriority.low: 1,
                TicketPriority.medium: 2,
                TicketPriority.high: 3,
                TicketPriority.critical: 4,
            },
            value=Ticket.priority,
        )
        primary = rank.desc() if descending else rank.asc()
        return (primary, created_break, id_break)
    if sort == "updated_at":
        column = Ticket.updated_at
        primary = column.desc() if descending else column.asc()
        return (primary, created_break, id_break)
    # created_at (default): the primary IS the first tie-break.
    primary = Ticket.created_at.desc() if descending else Ticket.created_at.asc()
    return (primary, id_break)


async def _lock_ticket(db: AsyncSession, ticket_id: int) -> Ticket:
    """`SELECT … FOR UPDATE` — first DB touch of every mutation, so
    conflicting concurrent actions serialize (research D4)."""
    result = await db.execute(
        select(Ticket).where(Ticket.id == ticket_id).with_for_update()
    )
    ticket = result.scalar_one_or_none()
    if ticket is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found"
        )
    return ticket


async def _resolve_approvers(db: AsyncSession) -> list[User]:
    """Active leaders of the Support team (research D1) — the designated
    approver set. Empty means the approval workflow is unconfigured."""
    result = await db.execute(
        select(User)
        .join(TeamLeader, TeamLeader.user_id == User.id)
        .join(Team, Team.id == TeamLeader.team_id)
        .where(Team.name.ilike(SUPPORT_TEAM_NAME), User.is_active.is_(True))
    )
    return list(result.scalars().unique().all())


async def _ensure_decider(
    db: AsyncSession, ticket: Ticket, actor: User
) -> None:
    """Designated-approver gate (FR-008, research D1/D10; 2026-11 amendment):
    the Super Admin is a full override and may decide any ticket (no 409 even
    when no Support leader is configured); otherwise a 403 for anyone but a
    Support team leader or the creator's team leader, 403 for the ticket's
    creator, and a 409 configuration error when no active Support leader
    exists at all."""
    if actor.id == ticket.created_by:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot decide your own ticket",
        )
    if actor.role == UserRole.super_admin:
        return
    if actor.role != UserRole.team_leader:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the designated approver or the creator's team leader may decide tickets",
        )
    creator_leader_ids = await led_team_member_ids(db, actor)
    if ticket.created_by in creator_leader_ids:
        return

    approvers = await _resolve_approvers(db)
    if not approvers:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No designated approver is configured "
            "(the Support team has no active leader)",
        )
    if actor.id not in {a.id for a in approvers}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the designated approver or the creator's team leader may decide tickets",
        )


async def _decide(
    db: AsyncSession,
    ticket_id: int,
    actor: User,
    target: TicketStatus,
    reason: str | None,
) -> Ticket:
    ticket = await _lock_ticket(db, ticket_id)
    # Decider gate first: the configuration-error 409 (no active Support
    # leader) must fire even when the would-be approver has since lost the
    # all-tickets visibility the role would otherwise grant (research D1).
    await _ensure_decider(db, ticket, actor)
    if not await _can_see_ticket(db, actor, ticket):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to view this ticket",
        )
    try:
        ticket_state_machine.assert_transition(ticket.status, target)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        ) from exc

    from_status = ticket.status
    ticket.status = target
    if target == TicketStatus.rejected:
        ticket.rejection_reason = reason
    event_type = (
        HistoryEventType.approved if target == TicketStatus.open
        else HistoryEventType.rejected
    )
    _add_history(
        db, ticket.id, event_type, actor,
        from_status=from_status,
        to_status=target,
        reason=reason,
    )
    await db.commit()
    await db.refresh(ticket)
    return ticket


async def approve_ticket(
    db: AsyncSession, ticket_id: int, actor: User
) -> Ticket:
    return await _decide(db, ticket_id, actor, TicketStatus.open, None)


async def reject_ticket(
    db: AsyncSession, ticket_id: int, actor: User, data: RejectRequest
) -> Ticket:
    return await _decide(
        db, ticket_id, actor, TicketStatus.rejected, data.reason
    )


WORKABLE_STATUSES = frozenset(
    {TicketStatus.open, TicketStatus.in_progress, TicketStatus.on_hold}
)


async def _ensure_can_assign(db: AsyncSession, actor: User) -> None:
    """Assignment is Super Admin / Support Team Leader only (FR-014)."""
    if actor.role == UserRole.super_admin or await _is_support_leader(db, actor):
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Only a Super Admin or the Support Team Leader may assign tickets",
    )


async def _validate_assignee(db: AsyncSession, assignee_id: int) -> User:
    result = await db.execute(select(User).where(User.id == assignee_id))
    assignee = result.scalar_one_or_none()
    if assignee is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )
    team = await db.get(Team, assignee.team_id) if assignee.team_id is not None else None
    in_support = (
        team is not None
        and team.name.lower() == SUPPORT_TEAM_NAME.lower()
        and assignee.is_active
        and assignee.role in (UserRole.team_member, UserRole.team_leader)
    )
    if not in_support:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Assignee must be an active Support Team member",
        )
    return assignee


async def assign_ticket(
    db: AsyncSession, ticket_id: int, assignee_id: int, actor: User
) -> Ticket:
    """Single self-contained assignment operation (FR-016, research D7): any
    future automated selection plugs in *upstream* of this call and can never
    bypass the human actor or the history record. Never changes status."""
    await _ensure_can_assign(db, actor)
    assignee = await _validate_assignee(db, assignee_id)

    ticket = await _lock_ticket(db, ticket_id)
    if not await _can_see_ticket(db, actor, ticket):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to view this ticket",
        )
    if ticket.status not in WORKABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Tickets can only be assigned while open, in progress, or on hold",
        )

    event_type = (
        HistoryEventType.assigned
        if ticket.assigned_to is None
        else HistoryEventType.reassigned
    )
    previous_assignee_id = ticket.assigned_to
    ticket.assigned_to = assignee.id
    _add_history(
        db, ticket.id, event_type, actor,
        previous_assignee_id=previous_assignee_id,
        new_assignee_id=assignee.id,
    )
    await db.commit()
    await db.refresh(ticket)
    return ticket


async def change_status(
    db: AsyncSession, ticket_id: int, actor: User, data: StatusChangeRequest
) -> Ticket:
    """Walk one legal edge of the FR-018 machine: row-locked, re-validated
    inside the lock; the assigned member (still active — enforced at the
    session layer) or a super_admin (FR-019); exactly one conflicting
    mutation wins per research D4."""
    ticket = await _lock_ticket(db, ticket_id)
    if not await _can_see_ticket(db, actor, ticket):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to view this ticket",
        )
    can_change = (
        actor.role == UserRole.super_admin
        or ticket.assigned_to == actor.id
    )
    if not can_change and actor.role == UserRole.team_leader:
        member_ids = await led_team_member_ids(db, actor)
        if ticket.created_by in member_ids:
            can_change = True

    if not can_change:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Only the assigned member, a Super Admin, or the responsible "
                "Team Leader may change this ticket's status"
            ),
        )
    try:
        ticket_state_machine.assert_transition(ticket.status, data.to_status)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        ) from exc

    from_status = ticket.status
    ticket.status = data.to_status
    # Feature 009 (research D4): a board-sourced change notes the method in
    # the history detail; manual changes stay byte-identical (detail NULL).
    detail = (
        StatusChangeDetail(source=data.source).model_dump()
        if data.source is not None
        else None
    )
    _add_history(
        db, ticket.id, HistoryEventType.status_changed, actor,
        from_status=from_status,
        to_status=data.to_status,
        detail=detail,
    )
    # Feature 009 (research D5): the other participant is notified inside
    # the SAME locked transaction — parity for manual and board changes
    # (FR-012) by construction.
    await notification_service.create_for_status_change(
        db, ticket, actor.id, data.to_status
    )
    await db.commit()
    await db.refresh(ticket)
    return ticket


# --- Feature 016: governed priority escalation (D8) -----------------------------------


async def change_priority(
    db: AsyncSession,
    ticket_id: int,
    actor: User,
    recommendation: "EscalationApplyRequest",
) -> tuple[TicketPriority, TicketPriority]:
    """The single governed priority-mutation path (feature 016, research
    D8): row-locked → scope gate (leader/admin per `_can_see_ticket`
    semantics, D11) → actionable-status check → strict ladder-step
    validation against the locked row → priority update → `priority_changed`
    history event (human actor, full recommendation detail) → immutable
    `escalation_decision_records` audit row → single commit (all-or-nothing).

    Conflicts raise typed HTTP errors the router maps as-is: 409 for a lost
    race / non-actionable ticket, 422 for an illegal ladder step (no
    downgrades, no skips — the suggestion is validated against the LOCKED
    row, never the stale client view)."""
    ticket = await _lock_ticket(db, ticket_id)
    if not await _can_see_ticket(db, actor, ticket):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ticket not found",
        )
    if ticket.status not in WORKABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Priority can only be escalated while the ticket is open, in progress, or on hold",
        )

    previous = ticket.priority
    suggested = recommendation.suggested_priority
    if suggested == previous:
        # Lost race: another actor already brought the ticket to the
        # suggested priority (edge case: one escalation applies, the other
        # receives a normal conflict outcome).
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The ticket is already at the suggested priority",
        )
    ladder = [TicketPriority.low, TicketPriority.medium, TicketPriority.high, TicketPriority.critical]
    if ladder.index(suggested) != ladder.index(previous) + 1:
        # Downgrades and skips are never legal echoes (no downgrade/skip).
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                "The suggested priority must be exactly one step above the "
                "ticket's current priority"
            ),
        )

    ticket.priority = suggested
    # Recorded exactly as the human confirmed it (validated echo, D10).
    detail = {
        "previous_priority": previous.value,
        "new_priority": suggested.value,
        "recommendation": {
            "risk_reason": recommendation.risk_reason,
            "suggested_priority": suggested.value,
            "evaluation_layer": recommendation.evaluation_layer,
            "model": recommendation.model,
            "rationale": recommendation.rationale,
        },
    }
    _add_history(
        db, ticket.id, HistoryEventType.priority_changed, actor,
        from_status=ticket.status,
        to_status=ticket.status,
        detail=detail,
    )
    # Final value read from the locked row, never trusted from the client.
    db.add(
        EscalationDecisionRecord(
            ticket_id=ticket.id,
            risk_reason=EscalationRiskReason(recommendation.risk_reason),
            suggested_priority=suggested,
            rationale=recommendation.rationale,
            evaluation_layer=EscalationEvaluationLayer(
                recommendation.evaluation_layer
            ),
            model=recommendation.model,
            final_priority=ticket.priority,
            acted_by=actor.id,
        )
    )
    await db.commit()
    await db.refresh(ticket)
    return previous, ticket.priority


class AiAssignOutcome(enum.Enum):
    """Result of the AI assignment attempt (feature 004, research D7)."""

    assigned = "assigned"
    # Ticket left the assignment stage before the lock — discard silently
    # (FR-008; a human or a previous task already resolved it).
    stale = "stale"
    # The recommended candidate is not currently an active Support member.
    candidate_not_eligible = "candidate_not_eligible"


async def assign_ticket_ai(
    db: AsyncSession,
    ticket_id: int,
    recommendation: RecommendationResponse,
    *,
    model: str,
    inputs_summary: AiInputsSummary,
) -> AiAssignOutcome:
    """Auto-assign from an AI recommendation (feature 004, FR-005/FR-008):
    row-locked, re-validated inside the lock (status open + unassigned, and
    the candidate re-checked fresh per research D7); writes `ai_assigned`
    with the full `AiRecommendationDetail` in the same transaction."""
    ticket = await _lock_ticket(db, ticket_id)
    if ticket.status is not TicketStatus.open or ticket.assigned_to is not None:
        return AiAssignOutcome.stale
    try:
        assignee = await _validate_assignee(
            db, recommendation.recommended_member_id
        )
    except HTTPException:
        return AiAssignOutcome.candidate_not_eligible

    ticket.assigned_to = assignee.id
    detail = AiRecommendationDetail(
        model=model,
        recommended_member_id=assignee.id,
        confidence=recommendation.confidence,
        reasoning=recommendation.reasoning,
        ranked_alternatives=recommendation.ranked_alternatives,
        inputs_summary=inputs_summary,
    )
    _add_history(
        db,
        ticket.id,
        HistoryEventType.ai_assigned,
        None,
        new_assignee_id=assignee.id,
        detail=detail.model_dump(),
    )
    await db.commit()
    await db.refresh(ticket)
    return AiAssignOutcome.assigned


async def record_ai_fallback(
    db: AsyncSession, ticket_id: int, detail: AiFallbackDetail
) -> None:
    """Append an `ai_fallback` entry (FR-014) with no human actor; the ticket
    itself is untouched and stays OPEN/unassigned in the manual flow."""
    _add_history(
        db,
        ticket_id,
        HistoryEventType.ai_fallback,
        None,
        detail=detail.model_dump(),
    )
    await db.commit()


async def can_view_ai_detail(db: AsyncSession, user: User) -> bool:
    """FR-016/FR-017 (research D6): recommendation details serialize only to
    super_admin and the Support Team Leader — the single enforcement point
    at the serializer edge (Constitution IV)."""
    return user.role == UserRole.super_admin or await _is_support_leader(
        db, user
    )


async def get_history(
    db: AsyncSession, viewer: User, ticket_id: int
) -> list[TicketHistory]:
    """Chronological audit trail, readable by everyone who can see the
    ticket (FR-023/FR-024). Read-only: no mutation path exists in this
    module — the append-only guarantee is structural (research D2)."""
    ticket = await get_ticket(db, viewer, ticket_id)  # visibility (FR-024)
    result = await db.execute(
        select(TicketHistory)
        .where(TicketHistory.ticket_id == ticket.id)
        .order_by(TicketHistory.created_at, TicketHistory.id)
    )
    return list(result.scalars().all())
