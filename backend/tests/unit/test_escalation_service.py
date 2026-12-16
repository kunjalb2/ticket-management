"""Escalation service unit tests (feature 016 — T006).

Detection rules (research D4–D7, D9): staleness thresholds per priority,
status-clock derivation from history, primary-reason precedence, one-step
ladder suggestions, condition fingerprints, dismissal suppression, scoped
summary counts, severity ordering, and the always-typed degradation path.
Pure helpers are tested without a database; pipeline behavior uses the
shared `db` fixture. No live AI call — the adapter seam is stubbed.
"""

from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from app.models.escalation import (
    EscalationDecisionRecord,
    EscalationDismissal,
    EvaluationLayer,
    RiskReason,
)
from app.models.ticket import Ticket, TicketPriority, TicketStatus
from app.models.ticket_comment import TicketComment
from app.models.ticket_history import HistoryEventType, TicketHistory
from app.models.user import User
from app.schemas.escalation import EscalationApplyRequest
from app.services import escalation_service, openai_client_adapter, ticket_service
from tests.conftest import make_ticket  # noqa: F401 — fixture import


def _days_ago(days: float) -> datetime:
    return datetime.now() - timedelta(days=days)


async def _age_ticket(db, ticket: Ticket, days: int) -> None:
    """Push the ticket and ALL its history rows `days` into the past —
    simulating no activity since creation (last_activity_at = max history
    created_at, which includes the `created` event)."""
    old = _days_ago(days)
    ticket.created_at = old
    result = await db.execute(
        select(TicketHistory).where(TicketHistory.ticket_id == ticket.id)
    )
    for row in result.scalars():
        row.created_at = old
    await db.flush()


async def _add_question(db, ticket: Ticket, author) -> TicketComment:
    comment = TicketComment(
        ticket_id=ticket.id, author_id=author.id, body="Any update?", is_question=True
    )
    db.add(comment)
    await db.flush()
    return comment


def _enable_ai(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.config import get_settings

    monkeypatch.setattr(
        get_settings(), "openai_api_key", "unit-key", raising=False
    )


def _stub_enrich(monkeypatch: pytest.MonkeyPatch, outcome: Exception | list):
    async def fake_enrich(candidates):
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(
        openai_client_adapter, "escalation_enrich", fake_enrich
    )


# --- Thresholds + staleness boundary (D4) ---------------------------------------


def test_staleness_thresholds_are_documented_defaults() -> None:
    assert escalation_service.STALENESS_THRESHOLD_DAYS == {
        TicketPriority.critical: 2,
        TicketPriority.high: 5,
        TicketPriority.medium: 10,
        TicketPriority.low: 14,
    }


def test_stale_just_over_threshold_flags() -> None:
    # medium tolerance = 10 days; 10 days + 1 hour is over.
    assert escalation_service.is_stale(
        TicketPriority.medium, _days_ago(10.05), datetime.now()
    )


def test_not_stale_just_under_threshold() -> None:
    assert not escalation_service.is_stale(
        TicketPriority.medium, _days_ago(9.9), datetime.now()
    )


def test_stale_boundary_is_inclusive() -> None:
    # `now − last_activity ≥ threshold` — exactly at threshold IS stale.
    assert escalation_service.is_stale(
        TicketPriority.medium, _days_ago(10), datetime.now()
    )


def test_higher_priority_shorter_tolerance() -> None:
    # 3 days idle: stale for critical (2d), fresh for low (14d).
    activity = _days_ago(3)
    now = datetime.now()
    assert escalation_service.is_stale(TicketPriority.critical, activity, now)
    assert not escalation_service.is_stale(TicketPriority.low, activity, now)


# --- Status clock from history (D4) ----------------------------------------------


def test_entered_status_at_from_latest_matching_status_changed(ticket_env) -> None:
    ticket = Ticket(
        category_id=ticket_env.category_open.id,
        description="x",
        priority=TicketPriority.medium,
        status=TicketStatus.in_progress,
        created_by=ticket_env.member_a.id,
        created_at=_days_ago(30),
    )
    older = TicketHistory(
        ticket_id=1, event_type=HistoryEventType.status_changed,
        to_status=TicketStatus.open, created_at=_days_ago(20),
    )
    newer = TicketHistory(
        ticket_id=1, event_type=HistoryEventType.status_changed,
        to_status=TicketStatus.in_progress, created_at=_days_ago(6),
    )
    other = TicketHistory(
        ticket_id=1, event_type=HistoryEventType.status_changed,
        to_status=TicketStatus.on_hold, created_at=_days_ago(2),
    )
    assert escalation_service.entered_status_at_from_history(
        [older, newer, other], ticket
    ) == newer.created_at


def test_entered_status_at_falls_back_to_created_at(ticket_env) -> None:
    ticket = Ticket(
        category_id=ticket_env.category_open.id,
        description="x",
        priority=TicketPriority.medium,
        status=TicketStatus.open,
        created_by=ticket_env.member_a.id,
        created_at=_days_ago(30),
    )
    # Only a non-matching status_changed event exists.
    row = TicketHistory(
        ticket_id=1, event_type=HistoryEventType.status_changed,
        to_status=TicketStatus.on_hold, created_at=_days_ago(2),
    )
    assert escalation_service.entered_status_at_from_history(
        [row], ticket
    ) == ticket.created_at
    assert escalation_service.entered_status_at_from_history([], ticket) == (
        ticket.created_at
    )


def test_last_activity_at_is_max_history_created_at(ticket_env) -> None:
    ticket = Ticket(
        category_id=ticket_env.category_open.id,
        description="x",
        priority=TicketPriority.medium,
        status=TicketStatus.open,
        created_by=ticket_env.member_a.id,
        created_at=_days_ago(30),
    )
    rows = [
        TicketHistory(
            ticket_id=1, event_type=HistoryEventType.created,
            created_at=_days_ago(30),
        ),
        TicketHistory(
            ticket_id=1, event_type=HistoryEventType.commented,
            created_at=_days_ago(3),
        ),
    ]
    assert escalation_service.last_activity_at_from_history(
        rows, ticket
    ) == rows[1].created_at
    assert escalation_service.last_activity_at_from_history(
        [], ticket
    ) == ticket.created_at


# --- Primary reason precedence (D6) ----------------------------------------------


def test_primary_reason_unanswered_question_wins() -> None:
    assert escalation_service.primary_reason(
        unanswered_question_id=7, stale=True
    ) == RiskReason.unanswered_question


def test_primary_reason_staleness_alone() -> None:
    assert escalation_service.primary_reason(
        unanswered_question_id=None, stale=True
    ) == RiskReason.staleness


def test_primary_reason_none_when_neither() -> None:
    assert escalation_service.primary_reason(
        unanswered_question_id=None, stale=False
    ) is None


# --- One-step priority ladder (D7) ------------------------------------------------


def test_ladder_step_is_exactly_one_up() -> None:
    assert escalation_service.ladder_step(TicketPriority.low) == TicketPriority.medium
    assert escalation_service.ladder_step(TicketPriority.medium) == TicketPriority.high
    assert escalation_service.ladder_step(TicketPriority.high) == TicketPriority.critical


def test_ladder_step_none_at_critical() -> None:
    assert escalation_service.ladder_step(TicketPriority.critical) is None


# --- Condition fingerprints (D9) ---------------------------------------------------


def test_fingerprint_unanswered_question_is_comment_id() -> None:
    fp = escalation_service.condition_fingerprint(
        RiskReason.unanswered_question,
        question_comment_id=42,
        entered_status_at=_days_ago(1),
    )
    assert fp == "question:42"


def test_fingerprint_staleness_is_entered_status_iso() -> None:
    entered = datetime(2026, 12, 10, 9, 0, 0)
    fp = escalation_service.condition_fingerprint(
        RiskReason.staleness,
        question_comment_id=None,
        entered_status_at=entered,
    )
    assert fp == f"status:{entered.isoformat()}"


# --- Pipeline: statuses, suppression, summary, ordering (DB-backed) ----------------


async def test_only_actionable_statuses_are_flagged(db, ticket_env) -> None:
    stale = await make_ticket(db, ticket_env.member_a, ticket_env.category_open)
    await _age_ticket(db, stale, 20)
    await db.commit()
    # pending_approval + done + rejected tickets, equally ancient.
    pending = await make_ticket(
        db, ticket_env.member_a, ticket_env.category_approval
    )
    await _age_ticket(db, pending, 20)
    done = await make_ticket(db, ticket_env.member_a, ticket_env.category_open)
    done.status = TicketStatus.done
    await _age_ticket(db, done, 20)
    rejected = await make_ticket(db, ticket_env.member_a, ticket_env.category_open)
    rejected.status = TicketStatus.rejected
    await _age_ticket(db, rejected, 20)
    await db.commit()

    result = await escalation_service.list_flags(db, ticket_env.leader)
    flagged_ids = {f.ticket_id for f in result.flags}
    assert stale.id in flagged_ids
    assert pending.id not in flagged_ids
    assert done.id not in flagged_ids
    assert rejected.id not in flagged_ids


async def test_ticket_appears_once_with_primary_reason(db, ticket_env) -> None:
    # Stale AND carrying an unanswered creator question → exactly one flag,
    # reason = unanswered_question (D6).
    ticket = await make_ticket(db, ticket_env.member_a, ticket_env.category_open)
    ticket.assigned_to = ticket_env.member_b.id  # respondent must exist (FR-016)
    await _age_ticket(db, ticket, 20)
    await _add_question(db, ticket, ticket_env.member_a)  # creator asks
    await db.commit()

    result = await escalation_service.list_flags(db, ticket_env.leader)
    mine = [f for f in result.flags if f.ticket_id == ticket.id]
    assert len(mine) == 1
    assert mine[0].risk_reason == RiskReason.unanswered_question
    assert mine[0].awaiting_response is True


async def test_unanswered_clears_without_dismissal(db, ticket_env) -> None:
    ticket = await make_ticket(db, ticket_env.member_a, ticket_env.category_open)
    ticket.assigned_to = ticket_env.member_b.id  # respondent must exist (FR-016)
    question = await _add_question(db, ticket, ticket_env.member_a)
    await db.commit()

    before = await escalation_service.list_flags(db, ticket_env.leader)
    assert any(f.ticket_id == ticket.id for f in before.flags)
    # The assignee replies — the condition resolves; flag clears with no
    # dismissal (FR-013). The ticket is fresh, so NO flag of any reason
    # remains afterwards.
    db.add(
        TicketComment(
            ticket_id=ticket.id,
            author_id=ticket_env.member_b.id,
            body="Fixed.",
            is_question=False,
        )
    )
    await db.commit()

    after = await escalation_service.list_flags(db, ticket_env.leader)
    assert not any(f.ticket_id == ticket.id for f in after.flags)
    assert question.id  # used for fingerprinting only


async def test_dismissal_suppresses_matching_fingerprint_only(
    db, ticket_env, monkeypatch
) -> None:
    _enable_ai(monkeypatch)
    ticket = await make_ticket(db, ticket_env.member_a, ticket_env.category_open)
    await _age_ticket(db, ticket, 20)
    entered = ticket.created_at
    await db.commit()

    db.add(
        EscalationDismissal(
            ticket_id=ticket.id,
            risk_reason=RiskReason.staleness,
            condition_fingerprint=escalation_service.condition_fingerprint(
                RiskReason.staleness,
                question_comment_id=None,
                entered_status_at=entered,
            ),
            dismissed_by=ticket_env.leader.id,
        )
    )
    await db.commit()

    result = await escalation_service.list_flags(db, ticket_env.leader)
    assert not any(f.ticket_id == ticket.id for f in result.flags)
    assert result.summary.dismissed >= 1


async def test_summary_counts_are_scoped_to_viewer(db, ticket_env) -> None:
    ticket = await make_ticket(db, ticket_env.member_a, ticket_env.category_open)
    await _age_ticket(db, ticket, 20)
    await db.commit()
    db.add(
        EscalationDecisionRecord(
            ticket_id=ticket.id,
            risk_reason=RiskReason.staleness,
            suggested_priority=TicketPriority.high,
            evaluation_layer=EvaluationLayer.rule_based,
            final_priority=TicketPriority.high,
            acted_by=ticket_env.leader.id,
        )
    )
    db.add(
        EscalationDismissal(
            ticket_id=ticket.id,
            risk_reason=RiskReason.staleness,
            condition_fingerprint="status:something",
            dismissed_by=ticket_env.leader.id,
        )
    )
    await db.commit()

    leader_view = await escalation_service.list_flags(db, ticket_env.leader)
    # ticket_env.leader leads "Support" → sees ALL tickets (active=1 here).
    assert leader_view.summary.active >= 1
    assert leader_view.summary.applied == 1
    assert leader_view.summary.dismissed == 1

    # Another leader (Operations) cannot see the Support ticket → zeroed.
    other_view = await escalation_service.list_flags(db, ticket_env.other_leader)
    assert other_view.summary.applied == 0
    assert other_view.summary.dismissed == 0
    assert all(f.ticket_id != ticket.id for f in other_view.flags)


async def test_ordering_unanswered_first_then_smallest_margin(
    db, ticket_env
) -> None:
    stale_low = await make_ticket(
        db, ticket_env.member_a, ticket_env.category_open, priority="low"
    )
    await _age_ticket(db, stale_low, 15)  # margin ≈ 14-15 → deep overdue
    stale_critical = await make_ticket(
        db, ticket_env.member_a, ticket_env.category_open, priority="critical"
    )
    await _age_ticket(db, stale_critical, 4)  # margin = 2-4 → 2 days overdue
    with_question = await make_ticket(
        db, ticket_env.member_a, ticket_env.category_open, priority="low"
    )
    with_question.assigned_to = ticket_env.member_b.id  # respondent (FR-016)
    await _age_ticket(db, with_question, 15)
    await _add_question(db, with_question, ticket_env.member_a)
    await db.commit()

    result = await escalation_service.list_flags(db, ticket_env.leader)
    reasons = [f.risk_reason for f in result.flags]
    assert RiskReason.unanswered_question in reasons
    # Every unanswered-question flag precedes every staleness flag.
    first_staleness = (
        reasons.index(RiskReason.staleness) if RiskReason.staleness in reasons else None
    )
    last_unanswered = max(
        i for i, r in enumerate(reasons) if r == RiskReason.unanswered_question
    )
    if first_staleness is not None:
        assert last_unanswered < first_staleness
    # Among staleness flags, the smaller remaining margin (more overdue —
    # critical here) comes first.
    stale_flags = [
        f for f in result.flags if f.risk_reason == RiskReason.staleness
    ]
    ids = [f.ticket_id for f in stale_flags]
    assert ids.index(stale_critical.id) < ids.index(stale_low.id)


# --- Degradation + enrichment merge (D3/D12, FR-011/FR-012) ------------------------


async def test_empty_api_key_degrades_to_rule_based_misconfigured(
    db, ticket_env, monkeypatch
) -> None:
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "openai_api_key", "", raising=False)
    ticket = await make_ticket(db, ticket_env.member_a, ticket_env.category_open)
    await _age_ticket(db, ticket, 20)
    await db.commit()

    result = await escalation_service.list_flags(db, ticket_env.leader)
    assert result.evaluation.layer == EvaluationLayer.rule_based
    assert result.evaluation.reason == "misconfigured"
    assert len(result.flags) >= 1
    flag = next(f for f in result.flags if f.ticket_id == ticket.id)
    assert flag.evaluation_layer == EvaluationLayer.rule_based
    assert flag.rationale is None
    assert flag.reason_text  # template text still present


@pytest.mark.parametrize(
    "error,reason",
    [
        (openai_client_adapter.AiTimeout("t"), "timeout"),
        (openai_client_adapter.AiUnavailable("u"), "unavailable"),
        (openai_client_adapter.AiInvalidResponse("i"), "invalid_response"),
    ],
)
async def test_adapter_errors_degrade_to_typed_rule_based(
    db, ticket_env, monkeypatch, error, reason
) -> None:
    _enable_ai(monkeypatch)
    _stub_enrich(monkeypatch, error)
    ticket = await make_ticket(db, ticket_env.member_a, ticket_env.category_open)
    await _age_ticket(db, ticket, 20)
    await db.commit()

    result = await escalation_service.list_flags(db, ticket_env.leader)
    assert result.evaluation.layer == EvaluationLayer.rule_based
    assert result.evaluation.reason == reason
    assert len(result.flags) >= 1  # deterministic flags survive (FR-012)
    flag = next(f for f in result.flags if f.ticket_id == ticket.id)
    assert flag.evaluation_layer == EvaluationLayer.rule_based
    assert flag.rationale is None


async def test_enrichment_merges_enriched_text(db, ticket_env, monkeypatch) -> None:
    _enable_ai(monkeypatch)
    ticket = await make_ticket(db, ticket_env.member_a, ticket_env.category_open)
    await _age_ticket(db, ticket, 20)
    await db.commit()

    draft = openai_client_adapter.EscalationEnrichmentDraft(
        ticket_id=ticket.id,
        reason_text="Idle far beyond the medium tolerance",
        rationale="Aging fast relative to its priority",
    )
    _stub_enrich(monkeypatch, [draft])

    result = await escalation_service.list_flags(db, ticket_env.leader)
    assert result.evaluation.layer == EvaluationLayer.ai_enriched
    assert result.evaluation.reason is None
    flag = next(f for f in result.flags if f.ticket_id == ticket.id)
    assert flag.reason_text == "Idle far beyond the medium tolerance"
    assert flag.rationale == "Aging fast relative to its priority"
    assert flag.evaluation_layer == EvaluationLayer.ai_enriched


async def test_zero_candidates_skips_ai_call(db, ticket_env, monkeypatch) -> None:
    _enable_ai(monkeypatch)

    async def exploding_enrich(candidates):  # must never be called
        raise AssertionError("adapter must not be called with zero candidates")

    monkeypatch.setattr(
        openai_client_adapter, "escalation_enrich", exploding_enrich
    )
    result = await escalation_service.list_flags(db, ticket_env.leader)
    assert result.flags == []
    assert result.evaluation.layer == EvaluationLayer.ai_enriched
    assert result.evaluation.reason is None


# --- Enrichment cap (D12) -----------------------------------------------------------


async def test_enrichment_capped_at_most_severe_candidates(
    db, ticket_env, monkeypatch
) -> None:
    _enable_ai(monkeypatch)
    seen: list[int] = []

    async def fake_enrich(candidates):
        seen.extend(c.ticket_id for c in candidates)
        return []

    monkeypatch.setattr(openai_client_adapter, "escalation_enrich", fake_enrich)

    stale_critical = await make_ticket(
        db, ticket_env.member_a, ticket_env.category_open, priority="critical"
    )
    await _age_ticket(db, stale_critical, 10)
    for _ in range(escalation_service.AI_ENRICHMENT_CAP):
        t = await make_ticket(db, ticket_env.member_a, ticket_env.category_open)
        await _age_ticket(db, t, 11)
    await db.commit()

    result = await escalation_service.list_flags(db, ticket_env.leader)
    assert len(result.flags) == escalation_service.AI_ENRICHMENT_CAP + 1
    assert len(seen) == escalation_service.AI_ENRICHMENT_CAP
    assert stale_critical.id in seen  # most severe always in the capped set
