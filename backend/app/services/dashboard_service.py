"""Dashboard aggregations — read-time projections over tickets and
ticket_history (feature 005, research D6). No caching, no materialized
counters: scoped selects with GROUP BY, async throughout (Constitution V).
"""

from collections import defaultdict

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.base import UserRole
from app.models.team import Team
from app.models.team_leader import TeamLeader
from app.models.ticket import Ticket, TicketPriority, TicketStatus
from app.models.ticket_history import HistoryEventType, TicketHistory
from app.models.user import User
from app.schemas.dashboard import (
    ActivityFeedItem,
    Dashboard,
    DecisionHistoryItem,
    MemberWorkload,
    PriorityBreakdown,
    StatusCounts,
    SuperAdminDashboard,
    SupportMemberDashboard,
    TeamLeaderDashboard,
    TeamMemberDashboard,
    TeamStat,
    TeamSummary,
)
from app.schemas.ticket import ActorSummary, TicketOut
from app.services.skill_profile_service import SUPPORT_TEAM_NAME
from app.services.ticket_service import apply_scope

ALL_STATUSES = (
    TicketStatus.open,
    TicketStatus.pending_approval,
    TicketStatus.in_progress,
    TicketStatus.on_hold,
    TicketStatus.done,
    TicketStatus.rejected,
)

WORKABLE_STATUSES = (
    TicketStatus.open,
    TicketStatus.in_progress,
    TicketStatus.on_hold,
)


def _counts(count_by_status: dict[TicketStatus, int]) -> StatusCounts:
    per = {s: count_by_status.get(s, 0) for s in ALL_STATUSES}
    return StatusCounts(**{s.value: n for s, n in per.items()}, total=sum(per.values()))


async def _is_support_member(db: AsyncSession, user: User) -> bool:
    """An active user whose own team is the Support team (research D1)."""
    if user.team_id is None or not user.is_active:
        return False
    team = await db.get(Team, user.team_id)
    return (
        team is not None
        and team.name.lower() == SUPPORT_TEAM_NAME.lower()
    )


# --- Super Admin section (US1) -------------------------------------------------


async def _status_counts_over(db: AsyncSession) -> StatusCounts:
    result = await db.execute(
        select(Ticket.status, func.count()).group_by(Ticket.status)
    )
    return _counts(dict(result.all()))


async def _team_stats(db: AsyncSession) -> list[TeamStat]:
    teams = list(
        (await db.execute(select(Team).order_by(Team.id))).scalars().all()
    )
    rows = (
        await db.execute(
            select(Team.id, Ticket.status, func.count())
            .join(User, Ticket.created_by == User.id)
            .join(Team, User.team_id == Team.id)
            .group_by(Team.id, Ticket.status)
        )
    ).all()
    per_team: dict[int, dict[TicketStatus, int]] = defaultdict(dict)
    for team_id, status, count in rows:
        per_team[team_id][status] = count
    return [
        TeamStat(
            team=TeamSummary.model_validate(team),
            status_counts=_counts(per_team.get(team.id, {})),
        )
        for team in teams
    ]


async def _member_workload(db: AsyncSession) -> list[MemberWorkload]:
    """One row per active Support-team member (research D6)."""
    members = list(
        (
            await db.execute(
                select(User)
                .join(Team, User.team_id == Team.id)
                .where(
                    Team.name.ilike(SUPPORT_TEAM_NAME), User.is_active.is_(True)
                )
                .order_by(User.id)
            )
        )
        .scalars()
        .unique()
        .all()
    )
    if not members:
        return []
    member_ids = [m.id for m in members]

    assigned_rows = (
        await db.execute(
            select(Ticket.assigned_to, func.count())
            .where(
                Ticket.assigned_to.in_(member_ids),
                Ticket.status.in_(WORKABLE_STATUSES),
            )
            .group_by(Ticket.assigned_to)
        )
    ).all()
    assigned_open = {user_id: n for user_id, n in assigned_rows}

    completed_rows = (
        await db.execute(
            select(Ticket.assigned_to, func.count())
            .where(
                Ticket.assigned_to.in_(member_ids),
                Ticket.status == TicketStatus.done,
            )
            .group_by(Ticket.assigned_to)
        )
    ).all()
    completed = {user_id: n for user_id, n in completed_rows}

    avg_hours = await _avg_completion_by_member(db, member_ids)

    return [
        MemberWorkload(
            member=ActorSummary.model_validate(m),
            assigned_open=assigned_open.get(m.id, 0),
            completed=completed.get(m.id, 0),
            avg_completion_hours=avg_hours.get(m.id),
        )
        for m in members
    ]


async def _avg_completion_by_member(
    db: AsyncSession, member_ids: list[int]
) -> dict[int, float]:
    """Average hours from each done ticket's last assignment event
    (fallback: ticket creation) to its done transition, per member
    (research D6) — paired in Python over the small completed set."""
    done_tickets = list(
        (
            await db.execute(
                select(Ticket).where(
                    Ticket.status == TicketStatus.done,
                    Ticket.assigned_to.in_(member_ids),
                )
            )
        )
        .scalars()
        .all()
    )
    if not done_tickets:
        return {}
    ticket_ids = [t.id for t in done_tickets]
    events = list(
        (
            await db.execute(
                select(TicketHistory)
                .where(TicketHistory.ticket_id.in_(ticket_ids))
                .order_by(TicketHistory.created_at, TicketHistory.id)
            )
        )
        .scalars()
        .all()
    )
    by_ticket: dict[int, list[TicketHistory]] = defaultdict(list)
    for e in events:
        by_ticket[e.ticket_id].append(e)

    totals: dict[int, list[float]] = defaultdict(list)
    for t in done_tickets:
        t_events = by_ticket.get(t.id, [])
        assignee = t.assigned_to
        assert assignee is not None  # done tickets are always assigned here
        assign_events = [
            e for e in t_events if e.new_assignee_id == assignee
        ]
        start = (
            assign_events[-1].created_at if assign_events else t.created_at
        )
        done_events = [
            e
            for e in t_events
            if e.event_type == HistoryEventType.status_changed
            and e.to_status == TicketStatus.done
        ]
        if not done_events:
            continue
        hours = (
            done_events[-1].created_at - start
        ).total_seconds() / 3600.0
        totals[assignee].append(max(hours, 0.0))
    return {
        member_id: sum(durations) / len(durations)
        for member_id, durations in totals.items()
    }


async def _super_admin_section(db: AsyncSession) -> SuperAdminDashboard:
    status_counts = await _status_counts_over(db)
    return SuperAdminDashboard(
        status_counts=status_counts,
        pending_approvals=status_counts.pending_approval,
        team_stats=await _team_stats(db),
        member_workload=await _member_workload(db),
    )


# --- Team Leader section (US2) --------------------------------------------------

async def _team_leader_section(
    db: AsyncSession, leader: User
) -> TeamLeaderDashboard:
    # Leader scope (Phase 2): created ∪ assigned ∪ raised by members of
    # teams the leader leads — the same scope as the shared list (research D2).
    stmt = await apply_scope(db, select(Ticket), leader)
    tickets = list(
        (await db.execute(stmt)).scalars().unique().all()
    )
    counts: dict[TicketStatus, int] = defaultdict(int)
    for t in tickets:
        counts[t.status] += 1

    pending = sorted(
        (t for t in tickets if t.status == TicketStatus.pending_approval),
        key=lambda t: (t.created_at, t.id),
        reverse=True,
    )

    history_rows = list(
        (
            await db.execute(
                select(TicketHistory)
                .where(
                    TicketHistory.actor_id == leader.id,
                    TicketHistory.event_type.in_(
                        (HistoryEventType.approved, HistoryEventType.rejected)
                    ),
                )
                .order_by(
                    TicketHistory.created_at.desc(), TicketHistory.id.desc()
                )
            )
        )
        .scalars()
        .all()
    )
    decision_history = [
        DecisionHistoryItem(
            ticket_id=row.ticket_id,
            decision=(
                "approved"
                if row.event_type == HistoryEventType.approved
                else "rejected"
            ),
            reason=row.reason,
            decided_at=row.created_at,
        )
        for row in history_rows
    ]

    return TeamLeaderDashboard(
        team_status_overview=_counts(dict(counts)),
        raised_count=len(tickets),
        pending_queue=[TicketOut.model_validate(t) for t in pending],
        decision_history=decision_history,
    )


# --- Support member section (US3) -----------------------------------------------

TICKET_PRIORITIES: tuple[TicketPriority, ...] = (
    TicketPriority.low,
    TicketPriority.medium,
    TicketPriority.high,
    TicketPriority.critical,
)


async def _support_member_section(
    db: AsyncSession, member: User
) -> SupportMemberDashboard:
    assigned_rows = (
        await db.execute(
            select(Ticket.status, func.count())
            .where(Ticket.assigned_to == member.id)
            .group_by(Ticket.status)
        )
    ).all()
    assigned_by_status = _counts(dict(assigned_rows))

    priority_rows = (
        await db.execute(
            select(Ticket.priority, func.count())
            .where(
                Ticket.assigned_to == member.id,
                Ticket.status.in_(WORKABLE_STATUSES),
            )
            .group_by(Ticket.priority)
        )
    ).all()
    per_priority: dict[TicketPriority, int] = {p: n for p, n in priority_rows}
    assigned_by_priority = PriorityBreakdown(
        **{p.value: per_priority.get(p, 0) for p in TICKET_PRIORITIES}
    )

    return SupportMemberDashboard(
        assigned_by_status=assigned_by_status,
        assigned_by_priority=assigned_by_priority,
    )


# --- Team member section (US4) --------------------------------------------------

ACTIVITY_FEED_CAP = 20


async def _team_member_section(
    db: AsyncSession, member: User
) -> TeamMemberDashboard:
    # Scope: tickets the caller raised (spec US4) — newest first.
    stmt = (
        select(Ticket)
        .where(Ticket.created_by == member.id)
        .order_by(Ticket.created_at.desc(), Ticket.id.desc())
    )
    my_tickets = list((await db.execute(stmt)).scalars().unique().all())
    counts: dict[TicketStatus, int] = defaultdict(int)
    for t in my_tickets:
        counts[t.status] += 1
    awaiting = sum(
        1
        for t in my_tickets
        if t.status == TicketStatus.open and t.assigned_to is None
    )

    # Recent activity: history events on the caller's raised tickets, newest
    # first, capped — AI `detail` payloads never serialized (003 FR-016/017).
    ticket_ids = [t.id for t in my_tickets]
    recent_activity: list[ActivityFeedItem] = []
    if ticket_ids:
        events = list(
            (
                await db.execute(
                    select(TicketHistory)
                    .where(TicketHistory.ticket_id.in_(ticket_ids))
                    .order_by(
                        TicketHistory.created_at.desc(),
                        TicketHistory.id.desc(),
                    )
                    .limit(ACTIVITY_FEED_CAP)
                )
            )
            .scalars()
            .all()
        )
        recent_activity = [
            ActivityFeedItem(
                ticket_id=e.ticket_id,
                event_type=e.event_type,
                actor=(
                    ActorSummary.model_validate(e.actor)
                    if e.actor is not None
                    else None
                ),
                from_status=e.from_status,
                to_status=e.to_status,
                created_at=e.created_at,
            )
            for e in events
        ]

    return TeamMemberDashboard(
        my_tickets=[TicketOut.model_validate(t) for t in my_tickets],
        status_counts=_counts(dict(counts)),
        awaiting_response_count=awaiting,
        recent_activity=recent_activity,
    )


# --- Payload assembly (sections filled in per user story) ----------------------


async def get_dashboard(db: AsyncSession, user: User) -> Dashboard:
    return Dashboard(
        super_admin=(
            await _super_admin_section(db)
            if user.role == UserRole.super_admin
            else None
        ),
        team_leader=(
            await _team_leader_section(db, user)
            if user.role == UserRole.team_leader
            else None
        ),
        team_member=(
            await _team_member_section(db, user)
            if user.role == UserRole.team_member
            else None
        ),
        support_member=(
            await _support_member_section(db, user)
            if await _is_support_member(db, user)
            else None
        ),
    )
