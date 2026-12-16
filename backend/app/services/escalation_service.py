"""Escalation risk flag service (feature 016, research D1–D13).

Detection is fully deterministic (D2): staleness thresholds per priority,
unanswered creator questions (shared comment_service semantics), a strict
one-step priority ladder, and a fixed severity order. The AI layer only
enriches text and degrades to typed template output — it can never decide,
reorder, or fail the request (FR-011/FR-012, SC-003).

Flags are derived at view time and never persisted (D1); dismissals and
applied-escalation decisions are append-only records (D9/D8). No update or
delete path exists for any record here — the audit trail is immutable
(Constitution Principle VII, verified structurally by tests).
"""

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.escalation import (
    EscalationDecisionRecord,
    EscalationDismissal,
    RiskReason,
)
from app.models.ticket import Ticket, TicketPriority, TicketStatus
from app.models.ticket_history import HistoryEventType, TicketHistory
from app.models.user import User
from app.core.config import get_settings
from app.schemas.escalation import (
    DegradationReason,
    EvaluationLayer,
    EscalationApplyOut,
    EscalationApplyRequest,
    EscalationDismissOut,
    EscalationFlagOut,
    EscalationFlagsOut,
    EscalationSummaryOut,
    EvaluationStatus,
)
from app.services import comment_service, openai_client_adapter, ticket_service
from app.services.openai_client_adapter import (
    AiInvalidResponse,
    AiTimeout,
    AiUnavailable,
    EscalationEnrichCandidate,
    EscalationEnrichmentDraft,
)

logger = logging.getLogger(__name__)

# Staleness tolerance per priority — higher priority ⇒ shorter wait (D4).
# Documented module constants, NOT settings: fine-tuning is out of scope
# for v1 (spec assumption).
STALENESS_THRESHOLD_DAYS: dict[TicketPriority, int] = {
    TicketPriority.critical: 2,
    TicketPriority.high: 5,
    TicketPriority.medium: 10,
    TicketPriority.low: 14,
}

# At most this many (most severe) candidates go to AI enrichment per pass
# (D12); the remainder keep deterministic template text.
AI_ENRICHMENT_CAP = 20

# Statuses eligible for flags — terminal and pending_approval are never
# evaluated (FR-001, FR-013). Mirrors ticket_service.WORKABLE_STATUSES.
_ACTIONABLE_STATUSES = frozenset(
    {TicketStatus.open, TicketStatus.in_progress, TicketStatus.on_hold}
)

_LADDER: list[TicketPriority] = [
    TicketPriority.low,
    TicketPriority.medium,
    TicketPriority.high,
    TicketPriority.critical,
]

# Plain-language status labels for template reason text.
_STATUS_LABELS = {
    TicketStatus.open: "Open",
    TicketStatus.in_progress: "In progress",
    TicketStatus.on_hold: "On hold",
}


# --- Pure detection helpers (unit-tested without a database) -------------------------


def ladder_step(priority: TicketPriority) -> TicketPriority | None:
    """Exactly one step up the ladder; None at critical — a critical flag is
    "pay attention" only (D7, US2-4)."""
    index = _LADDER.index(priority)
    if index + 1 >= len(_LADDER):
        return None
    return _LADDER[index + 1]


def is_stale(
    priority: TicketPriority, last_activity_at: datetime, now: datetime
) -> bool:
    """`now − last_activity ≥ threshold days` for the ticket's priority
    (D4) — exactly at the threshold IS stale."""
    threshold = STALENESS_THRESHOLD_DAYS[priority]
    return (now - last_activity_at) >= timedelta(days=threshold)


def primary_reason(
    unanswered_question_id: int | None, stale: bool
) -> RiskReason | None:
    """Deterministic severity precedence: unanswered_question > staleness
    (D6); None when no condition applies."""
    if unanswered_question_id is not None:
        return RiskReason.unanswered_question
    if stale:
        return RiskReason.staleness
    return None


def condition_fingerprint(
    risk_reason: RiskReason,
    *,
    question_comment_id: int | None,
    entered_status_at: datetime,
) -> str:
    """Server-derived occurrence id (D9): the unanswered question comment's
    id, or the status-clock ISO timestamp — the client cannot forge
    suppression of a future occurrence (D10)."""
    if risk_reason == RiskReason.unanswered_question:
        assert question_comment_id is not None  # caller computes it first
        return f"question:{question_comment_id}"
    return f"status:{entered_status_at.isoformat()}"


def entered_status_at_from_history(
    history_rows: list[TicketHistory], ticket: Ticket
) -> datetime:
    """`created_at` of the LATEST status_changed event whose to_status is
    the ticket's current status, else ticket.created_at (D4)."""
    matching: list[datetime] = [
        row.created_at
        for row in history_rows
        if row.event_type == HistoryEventType.status_changed
        and row.to_status == ticket.status
        and row.created_at is not None
    ]
    return max(matching) if matching else ticket.created_at


def last_activity_at_from_history(
    history_rows: list[TicketHistory], ticket: Ticket
) -> datetime:
    """max(created_at) over the ticket's history rows, else
    ticket.created_at (D4) — the `created` event counts as activity."""
    stamps: list[datetime] = [
        row.created_at for row in history_rows if row.created_at is not None
    ]
    return max(stamps) if stamps else ticket.created_at


def template_reason_text(
    risk_reason: RiskReason,
    *,
    status: TicketStatus,
    priority: TicketPriority,
    last_activity_at: datetime,
    now: datetime,
) -> str:
    """Deterministic fallback phrasing (D3) — always available, never an
    error."""
    if risk_reason == RiskReason.unanswered_question:
        return "An unanswered question on this ticket is awaiting a reply"
    age_days = max(0, (now - last_activity_at).days)
    label = _STATUS_LABELS[status]
    return (
        f"{label} {age_days} days at {priority.value} priority "
        f"with no recent activity"
    )


@dataclass
class _Candidate:
    """One derived flag candidate before enrichment/suppression output."""

    ticket: Ticket
    risk_reason: RiskReason
    question_comment_id: int | None
    entered_status_at: datetime
    last_activity_at: datetime
    margin_seconds: float  # remaining tolerance before the stale threshold

    @property
    def fingerprint(self) -> str:
        return condition_fingerprint(
            self.risk_reason,
            question_comment_id=self.question_comment_id,
            entered_status_at=self.entered_status_at,
        )

    @property
    def sort_key(self) -> tuple[int, float]:
        """Unanswered questions first, then the smallest remaining margin
        (most overdue first) — deterministic severity order (D2/D6)."""
        return (
            0 if self.risk_reason == RiskReason.unanswered_question else 1,
            self.margin_seconds,
        )

    def to_enrich_candidate(self) -> EscalationEnrichCandidate:
        """Ticket-own content only (FR-014) — no user-identifying data."""
        return EscalationEnrichCandidate(
            ticket_id=self.ticket.id,
            description=self.ticket.description,
            status=self.ticket.status.value,
            priority=self.ticket.priority.value,
            entered_status_at=self.entered_status_at.isoformat(),
            last_activity_at=self.last_activity_at.isoformat(),
            awaiting_response=self.risk_reason == RiskReason.unanswered_question,
        )


# --- Flag list (US1, T009/T010) --------------------------------------------------------


async def list_flags(db: AsyncSession, viewer: User) -> EscalationFlagsOut:
    """One evaluation pass over the caller's scope (research D1). Always a
    valid payload — AI-side failures degrade to `rule_based` + a typed
    machine-readable reason, never an HTTP error (FR-011/FR-012, SC-003)."""
    now = datetime.now()

    stmt = select(Ticket).where(Ticket.status.in_(_ACTIONABLE_STATUSES))
    stmt = await ticket_service.apply_scope(db, stmt, viewer)
    tickets = list((await db.execute(stmt)).scalars().unique().all())

    candidates = await _detect_candidates(db, tickets, now)
    candidates = await _drop_suppressed(db, candidates)
    candidates.sort(key=lambda c: c.sort_key)

    layer, degradation, drafts = await _enrich(candidates)

    drafts_by_ticket = {
        d.ticket_id: d for d in drafts if d.ticket_id in {c.ticket.id for c in candidates}
    } if drafts else {}

    flags = [
        _build_flag(c, now, drafts_by_ticket.get(c.ticket.id), layer)
        for c in candidates
    ]
    active, applied, dismissed = await _summary_counts(db, tickets, len(flags))
    return EscalationFlagsOut(
        flags=flags,
        summary=EscalationSummaryOut(
            active=active, applied=applied, dismissed=dismissed
        ),
        evaluation=EvaluationStatus(layer=layer, reason=degradation),
    )


async def _detect_candidates(
    db: AsyncSession, tickets: list[Ticket], now: datetime
) -> list[_Candidate]:
    """Batched detection (data-model.md algorithm steps 2–4): one history
    IN-query grouped in Python, one batched unanswered-question map —
    never N+1 (the `awaiting_response_map` precedent)."""
    if not tickets:
        return []
    history: dict[int, list[TicketHistory]] = {t.id: [] for t in tickets}
    rows = await db.execute(
        select(TicketHistory).where(
            TicketHistory.ticket_id.in_([t.id for t in tickets])
        )
    )
    for row in rows.scalars():
        history[row.ticket_id].append(row)
    question_ids = await comment_service.unanswered_question_map(db, tickets)

    candidates: list[_Candidate] = []
    for ticket in tickets:
        ticket_history = history[ticket.id]
        entered = entered_status_at_from_history(ticket_history, ticket)
        last_activity = last_activity_at_from_history(ticket_history, ticket)
        stale = is_stale(ticket.priority, last_activity, now)
        qid = question_ids.get(ticket.id)
        reason = primary_reason(qid, stale)
        if reason is None:
            continue
        threshold = STALENESS_THRESHOLD_DAYS[ticket.priority]
        candidates.append(
            _Candidate(
                ticket=ticket,
                risk_reason=reason,
                question_comment_id=qid if reason == RiskReason.unanswered_question else None,
                entered_status_at=entered,
                last_activity_at=last_activity,
                margin_seconds=(
                    last_activity + timedelta(days=threshold) - now
                ).total_seconds(),
            )
        )
    return candidates


async def _drop_suppressed(
    db: AsyncSession, candidates: list[_Candidate]
) -> list[_Candidate]:
    """Hide a computed flag iff a dismissal exists for its exact condition
    occurrence (ticket, reason, fingerprint) — D9. One batched query."""
    if not candidates:
        return []
    rows = await db.execute(
        select(EscalationDismissal).where(
            EscalationDismissal.ticket_id.in_([c.ticket.id for c in candidates])
        )
    )
    suppressed = {
        (d.ticket_id, RiskReason(d.risk_reason).value, d.condition_fingerprint)
        for d in rows.scalars()
    }
    return [
        c for c in candidates
        if (c.ticket.id, c.risk_reason.value, c.fingerprint) not in suppressed
    ]


async def _enrich(
    candidates: list[_Candidate],
) -> tuple[EvaluationLayer, DegradationReason | None, list[EscalationEnrichmentDraft]]:
    """AI text enrichment for the capped most-severe candidates (D12).
    Any AiError degrades the WHOLE pass to typed rule_based output (D3);
    it can never raise (FR-011). Zero candidates / empty key short-circuit."""
    settings = get_settings()
    if not settings.openai_api_key:
        return "rule_based", "misconfigured", []
    if not candidates:
        return "ai_enriched", None, []
    capped = candidates[:AI_ENRICHMENT_CAP]
    try:
        drafts = await openai_client_adapter.escalation_enrich(
            [c.to_enrich_candidate() for c in capped]
        )
    except AiTimeout:
        return "rule_based", "timeout", []
    except AiUnavailable:
        return "rule_based", "unavailable", []
    except AiInvalidResponse:
        return "rule_based", "invalid_response", []
    return "ai_enriched", None, drafts


def _build_flag(
    candidate: _Candidate,
    now: datetime,
    draft: EscalationEnrichmentDraft | None,
    pass_layer: EvaluationLayer,
) -> EscalationFlagOut:
    """Merge enriched text (when this candidate was enriched) or template
    text; the per-flag layer records what produced ITS reason_text (D3)."""
    reason_text: str | None = (
        draft.reason_text.strip() if draft and draft.reason_text else None
    )
    rationale: str | None = (
        draft.rationale.strip() if draft and draft.rationale else None
    )
    if reason_text is None:
        reason_text = template_reason_text(
            candidate.risk_reason,
            status=candidate.ticket.status,
            priority=candidate.ticket.priority,
            last_activity_at=candidate.last_activity_at,
            now=now,
        )
        flag_layer: EvaluationLayer = "rule_based"
    else:
        flag_layer = "ai_enriched"
    return EscalationFlagOut(
        ticket_id=candidate.ticket.id,
        status=candidate.ticket.status,
        priority=candidate.ticket.priority,
        risk_reason=candidate.risk_reason.value,
        reason_text=reason_text,
        entered_status_at=candidate.entered_status_at,
        last_activity_at=candidate.last_activity_at,
        awaiting_response=candidate.risk_reason == RiskReason.unanswered_question,
        suggested_priority=ladder_step(candidate.ticket.priority),
        rationale=rationale,
        evaluation_layer=flag_layer,
    )


async def _summary_counts(
    db: AsyncSession, scoped_tickets: list[Ticket], active: int
) -> tuple[int, int, int]:
    """US4 scoped counts (data-model.md step 7): two counted queries of the
    record tables against the scoped ticket set — batched, never N+1."""
    if not scoped_tickets:
        return active, 0, 0
    ids = [t.id for t in scoped_tickets]
    applied = (
        await db.execute(
            select(func.count())
            .select_from(EscalationDecisionRecord)
            .where(EscalationDecisionRecord.ticket_id.in_(ids))
        )
    ).scalar_one()
    dismissed = (
        await db.execute(
            select(func.count())
            .select_from(EscalationDismissal)
            .where(EscalationDismissal.ticket_id.in_(ids))
        )
    ).scalar_one()
    return active, int(applied), int(dismissed)


# --- Applied escalation (US2, D8/D10) ---------------------------------------------------


async def apply_escalation(
    db: AsyncSession, viewer: User, ticket_id: int, data: EscalationApplyRequest
) -> EscalationApplyOut:
    """Validated-echo orchestration (D10): the server re-validates
    everything against the LOCKED ticket, then applies through the governed
    `ticket_service.change_priority` path. The recommendation is recorded
    exactly as the human confirmed it (FR-005/FR-007)."""
    previous, new = await ticket_service.change_priority(db, ticket_id, viewer, data)
    return EscalationApplyOut(
        ticket_id=ticket_id,
        previous_priority=previous,
        new_priority=new,
    )


# --- Dismissal (US3, D9/D10) -------------------------------------------------------------

async def _scoped_ticket(
    db: AsyncSession, viewer: User, ticket_id: int
) -> Ticket:
    """Out-of-scope tickets are indistinguishable from nonexistent ones
    (FR-008, contract: 404) — unlike the read-side `get_ticket`, which
    distinguishes with 403."""
    ticket = (
        await db.execute(select(Ticket).where(Ticket.id == ticket_id))
    ).scalar_one_or_none()
    if ticket is None or not await ticket_service._can_see_ticket(
        db, viewer, ticket
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found"
        )
    return ticket


async def dismiss_flag(
    db: AsyncSession,
    viewer: User,
    ticket_id: int,
    risk_reason: RiskReason,
) -> EscalationDismissOut:
    """Record a dismissal against the flag's CURRENT occurrence — the
    fingerprint is computed server-side from current data (D9/D10); a
    duplicate dismissal of the same fingerprint is a typed 409 (idempotent
    guard, no second row). The ticket itself is never modified (FR-010)."""
    ticket = await _scoped_ticket(db, viewer, ticket_id)
    now = datetime.now()

    if risk_reason == RiskReason.unanswered_question:
        question_map = await comment_service.unanswered_question_map(db, [ticket])
        qid = question_map[ticket.id]
        if qid is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This ticket has no unanswered creator question right now",
            )
        fingerprint = condition_fingerprint(
            risk_reason, question_comment_id=qid, entered_status_at=ticket.created_at
        )
    else:
        rows = await db.execute(
            select(TicketHistory).where(TicketHistory.ticket_id == ticket.id)
        )
        history_rows: list[TicketHistory] = list(rows.scalars().all())
        entered = entered_status_at_from_history(history_rows, ticket)
        fingerprint = condition_fingerprint(
            risk_reason, question_comment_id=None, entered_status_at=entered
        )

    existing = (
        await db.execute(
            select(EscalationDismissal).where(
                EscalationDismissal.ticket_id == ticket.id,
                EscalationDismissal.risk_reason == risk_reason,
                EscalationDismissal.condition_fingerprint == fingerprint,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This flag occurrence was already dismissed",
        )

    db.add(
        EscalationDismissal(
            ticket_id=ticket.id,
            risk_reason=risk_reason,
            condition_fingerprint=fingerprint,
            dismissed_by=viewer.id,
        )
    )
    await db.commit()
    return EscalationDismissOut(ticket_id=ticket.id, risk_reason=risk_reason.value)
