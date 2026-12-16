"""Integration tests — escalation endpoints (feature 016).

Covers GET /api/escalation-flags (T007: scoping, roles, degradation),
POST /{ticket_id}/escalate (T016/T018: governed priority change with the
full Principle-VII audit trail, conflicts), POST /{ticket_id}/dismiss
(T021/T022: fingerprint suppression lifecycle), and scoped summary counts
(T027). No live AI call — the adapter seam is stubbed (research D9).
"""

import inspect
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
from app.services import openai_client_adapter
from app.services.openai_client_adapter import EscalationEnrichmentDraft
from tests.conftest import login_as, make_ticket  # noqa: F401 — fixture import


def _days_ago(days: float) -> datetime:
    return datetime.now() - timedelta(days=days)


async def _age_ticket(db, ticket: Ticket, days: int) -> None:
    """Push ticket + all history rows into the past (no activity since)."""
    old = _days_ago(days)
    ticket.created_at = old
    rows = await db.execute(
        select(TicketHistory).where(TicketHistory.ticket_id == ticket.id)
    )
    for row in rows.scalars():
        row.created_at = old
    await db.flush()


async def make_api_ticket(db, ticket_env, *, priority="medium"):
    return await make_ticket(
        db, ticket_env.member_a, ticket_env.category_open, priority=priority
    )


async def make_stale_ticket(db, ticket_env, *, priority="medium", days=20):
    ticket = await make_api_ticket(db, ticket_env, priority=priority)
    await _age_ticket(db, ticket, days)
    return ticket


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
        get_settings(), "openai_api_key", "integration-key", raising=False
    )


def _stub_enrich(monkeypatch: pytest.MonkeyPatch, outcome):
    async def fake_enrich(candidates):
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(
        openai_client_adapter, "escalation_enrich", fake_enrich
    )


async def _seed_question_ticket(db, ticket_env) -> Ticket:
    """Creator question awaiting the assignee's reply — the unanswered flag
    needs an assignee (unassigned tickets have no respondent, FR-016)."""
    ticket = await make_api_ticket(db, ticket_env)
    ticket.assigned_to = ticket_env.member_b.id
    await _add_question(db, ticket, ticket_env.member_a)
    return ticket


APPLY_PAYLOAD = {
    "risk_reason": "staleness",
    "suggested_priority": "high",
    "evaluation_layer": "rule_based",
}


# --- GET /api/escalation-flags (T007 — US1) ------------------------------------------


async def test_get_requires_authentication(client) -> None:
    assert (await client.get("/api/escalation-flags")).status_code == 401


async def test_get_forbidden_for_team_member(client, db, ticket_env) -> None:
    await login_as(client, db, ticket_env.member_a)
    assert (await client.get("/api/escalation-flags")).status_code == 403
    assert "flags" not in (await client.get("/api/escalation-flags")).json()


async def test_leader_sees_scoped_flags_with_suggestion(
    client, db, ticket_env
) -> None:
    stale = await make_stale_ticket(db, ticket_env)
    await db.commit()
    await login_as(client, db, ticket_env.leader)

    res = await client.get("/api/escalation-flags")
    assert res.status_code == 200, res.text
    body = res.json()
    flag = next(f for f in body["flags"] if f["ticket_id"] == stale.id)
    assert flag["risk_reason"] == "staleness"
    assert flag["suggested_priority"] == "high"
    assert flag["priority"] == "medium"
    assert flag["status"] == "open"
    assert flag["reason_text"]
    assert flag["entered_status_at"]
    assert flag["last_activity_at"]
    assert flag["awaiting_response"] is False


async def test_support_leader_and_super_admin_see_all(
    client, db, ticket_env
) -> None:
    # Ticket raised by a SUPPORT member — outside the Operations leader's
    # scope (requester's team), but visible to the Support leader/admin.
    ticket = await make_api_ticket(db, ticket_env)
    await _age_ticket(db, ticket, 20)
    await db.commit()

    await login_as(client, db, ticket_env.other_leader)
    other_view = (await client.get("/api/escalation-flags")).json()
    assert all(f["ticket_id"] != ticket.id for f in other_view["flags"])

    await login_as(client, db, ticket_env.leader)  # Support leader → all
    leader_view = (await client.get("/api/escalation-flags")).json()
    assert any(f["ticket_id"] == ticket.id for f in leader_view["flags"])

    await login_as(client, db, ticket_env.admin)
    admin_view = (await client.get("/api/escalation-flags")).json()
    assert any(f["ticket_id"] == ticket.id for f in admin_view["flags"])


@pytest.mark.parametrize(
    "error,reason",
    [
        (openai_client_adapter.AiTimeout("t"), "timeout"),
        (openai_client_adapter.AiUnavailable("u"), "unavailable"),
        (openai_client_adapter.AiInvalidResponse("i"), "invalid_response"),
    ],
)
async def test_degradation_is_always_200_rule_based(
    client, db, ticket_env, monkeypatch, error, reason
) -> None:
    _enable_ai(monkeypatch)
    _stub_enrich(monkeypatch, error)
    ticket = await make_stale_ticket(db, ticket_env)
    await db.commit()
    await login_as(client, db, ticket_env.leader)

    res = await client.get("/api/escalation-flags")
    assert res.status_code == 200, res.text  # never an HTTP error (FR-011)
    body = res.json()
    assert body["evaluation"]["layer"] == "rule_based"
    assert body["evaluation"]["reason"] == reason
    flag = next(f for f in body["flags"] if f["ticket_id"] == ticket.id)
    assert flag["reason_text"]  # template text
    assert flag["evaluation_layer"] == "rule_based"
    assert "rationale" not in flag  # response_model_exclude_none


async def test_empty_api_key_misconfigured_degradation(
    client, db, ticket_env
) -> None:
    # .env.testing keeps OPENAI_API_KEY empty — no monkeypatch at all.
    ticket = await make_stale_ticket(db, ticket_env)
    await db.commit()
    await login_as(client, db, ticket_env.leader)

    res = await client.get("/api/escalation-flags")
    assert res.status_code == 200
    body = res.json()
    assert body["evaluation"]["layer"] == "rule_based"
    assert body["evaluation"]["reason"] == "misconfigured"
    assert any(f["ticket_id"] == ticket.id for f in body["flags"])
    assert all("rationale" not in f for f in body["flags"])


async def test_ai_enriched_path_enriches_flags(
    client, db, ticket_env, monkeypatch
) -> None:
    _enable_ai(monkeypatch)
    ticket = await make_stale_ticket(db, ticket_env)
    await db.commit()
    drafts = [
        EscalationEnrichmentDraft(
            ticket_id=ticket.id,
            reason_text=f"Enriched reason for ticket {ticket.id}",
            rationale=f"Enriched rationale for ticket {ticket.id}",
        )
    ]
    _stub_enrich(monkeypatch, drafts)
    await login_as(client, db, ticket_env.leader)

    res = await client.get("/api/escalation-flags")
    assert res.status_code == 200
    body = res.json()
    assert body["evaluation"]["layer"] == "ai_enriched"
    assert body["evaluation"].get("reason") is None  # exclude_none omits it
    flag = next(f for f in body["flags"] if f["ticket_id"] == ticket.id)
    assert flag["reason_text"] == f"Enriched reason for ticket {ticket.id}"
    assert flag["rationale"] == f"Enriched rationale for ticket {ticket.id}"
    assert flag["evaluation_layer"] == "ai_enriched"


# --- POST /{ticket_id}/escalate (T016 — US2, Principle VII) ---------------------------


async def test_escalate_happy_path_full_audit(
    client, db, ticket_env
) -> None:
    ticket = await make_stale_ticket(db, ticket_env)  # medium → suggests high
    await db.commit()
    await login_as(client, db, ticket_env.leader)

    res = await client.post(
        f"/api/escalation-flags/{ticket.id}/escalate",
        json={
            "risk_reason": "staleness",
            "suggested_priority": "high",
            "rationale": "Stale beyond tolerance",
            "evaluation_layer": "ai_enriched",
            "model": "gpt-4.1-mini",
        },
    )
    assert res.status_code == 200, res.text
    assert res.json() == {
        "ticket_id": ticket.id,
        "previous_priority": "medium",
        "new_priority": "high",
    }

    # Ticket updated through the governed path — priority only.
    fresh = await db.get(Ticket, ticket.id)
    assert fresh.priority == TicketPriority.high
    assert fresh.status == TicketStatus.open

    # History: priority_changed with the human actor + recommendation detail.
    rows = await db.execute(
        select(TicketHistory)
        .where(TicketHistory.ticket_id == ticket.id)
        .order_by(TicketHistory.id)
    )
    events = list(rows.scalars())
    priority_events = [
        e for e in events if e.event_type == HistoryEventType.priority_changed
    ]
    assert len(priority_events) == 1
    event = priority_events[0]
    assert event.actor_id == ticket_env.leader.id  # human actor (FR-006)
    assert event.detail == {
        "previous_priority": "medium",
        "new_priority": "high",
        "recommendation": {
            "risk_reason": "staleness",
            "suggested_priority": "high",
            "evaluation_layer": "ai_enriched",
            "model": "gpt-4.1-mini",
            "rationale": "Stale beyond tolerance",
        },
    }

    # Immutable audit row: recommendation + provenance + final value (FR-007).
    records = await db.execute(
        select(EscalationDecisionRecord).where(
            EscalationDecisionRecord.ticket_id == ticket.id
        )
    )
    record = records.scalars().one()
    assert record.risk_reason == RiskReason.staleness
    assert record.suggested_priority == TicketPriority.high
    assert record.evaluation_layer == EvaluationLayer.ai_enriched
    assert record.model == "gpt-4.1-mini"
    assert record.rationale == "Stale beyond tolerance"
    assert record.final_priority == TicketPriority.high
    assert record.acted_by == ticket_env.leader.id

    # Regression (quickstart walk): the ticket-history endpoint must
    # serialize the priority_changed detail — the detail union gained a
    # PriorityChangeDetail member for exactly this shape.
    res = await client.get(f"/api/tickets/{ticket.id}/history")
    assert res.status_code == 200, res.text
    api_events = [
        e for e in res.json() if e["event_type"] == "priority_changed"
    ]
    assert len(api_events) == 1
    assert api_events[0]["detail"] == {
        "previous_priority": "medium",
        "new_priority": "high",
        "recommendation": {
            "risk_reason": "staleness",
            "suggested_priority": "high",
            "evaluation_layer": "ai_enriched",
            "model": "gpt-4.1-mini",
            "rationale": "Stale beyond tolerance",
        },
    }


async def test_escalate_rejects_non_ladder_steps_422(
    client, db, ticket_env
) -> None:
    ticket = await make_stale_ticket(db, ticket_env)  # medium
    await db.commit()
    await login_as(client, db, ticket_env.leader)

    # A two-step jump is not a legal ladder step.
    res = await client.post(
        f"/api/escalation-flags/{ticket.id}/escalate",
        json={**APPLY_PAYLOAD, "suggested_priority": "critical"},
    )
    assert res.status_code == 422
    # A downgrade is equally illegal.
    res = await client.post(
        f"/api/escalation-flags/{ticket.id}/escalate",
        json={**APPLY_PAYLOAD, "suggested_priority": "low"},
    )
    assert res.status_code == 422
    # The same value as current is the lost-race conflict, not a new step.
    res = await client.post(
        f"/api/escalation-flags/{ticket.id}/escalate",
        json={**APPLY_PAYLOAD, "suggested_priority": "medium"},
    )
    assert res.status_code == 409


async def test_escalate_lost_race_409_leaves_everything_untouched(
    client, db, ticket_env
) -> None:
    ticket = await make_stale_ticket(db, ticket_env)
    # Another actor already brought the ticket to the suggested priority.
    ticket.priority = TicketPriority.high
    await db.commit()
    await login_as(client, db, ticket_env.leader)

    res = await client.post(
        f"/api/escalation-flags/{ticket.id}/escalate", json=APPLY_PAYLOAD
    )
    assert res.status_code == 409

    # Byte-untouched regression (US2-3 at the API boundary): no history, no
    # record, priority unchanged by the rejected attempt.
    fresh = await db.get(Ticket, ticket.id)
    assert fresh.priority == TicketPriority.high
    rows = await db.execute(
        select(TicketHistory).where(
            TicketHistory.ticket_id == ticket.id,
            TicketHistory.event_type == HistoryEventType.priority_changed,
        )
    )
    assert rows.scalars().all() == []
    records = await db.execute(select(EscalationDecisionRecord))
    assert records.scalars().all() == []


async def test_escalate_rejected_when_no_longer_actionable(
    client, db, ticket_env
) -> None:
    ticket = await make_stale_ticket(db, ticket_env)
    ticket.status = TicketStatus.done
    await db.commit()
    await login_as(client, db, ticket_env.leader)
    res = await client.post(
        f"/api/escalation-flags/{ticket.id}/escalate", json=APPLY_PAYLOAD
    )
    assert res.status_code == 409


async def test_escalate_rejected_when_pending_approval(
    client, db, ticket_env
) -> None:
    ticket = await make_api_ticket(db, ticket_env)
    ticket.status = TicketStatus.pending_approval
    await db.commit()
    await login_as(client, db, ticket_env.leader)
    res = await client.post(
        f"/api/escalation-flags/{ticket.id}/escalate", json=APPLY_PAYLOAD
    )
    assert res.status_code == 409


async def test_escalate_out_of_scope_and_missing_404(
    client, db, ticket_env
) -> None:
    ticket = await make_stale_ticket(db, ticket_env)
    await db.commit()
    # other_leader cannot see the Support ticket — indistinguishable from
    # a nonexistent one (FR-008).
    await login_as(client, db, ticket_env.other_leader)
    assert (
        await client.post(
            f"/api/escalation-flags/{ticket.id}/escalate", json=APPLY_PAYLOAD
        )
    ).status_code == 404
    assert (
        await client.post(
            "/api/escalation-flags/999999/escalate", json=APPLY_PAYLOAD
        )
    ).status_code == 404


async def test_escalate_denied_for_member_403_and_unauth_401(
    client, db, ticket_env
) -> None:
    ticket = await make_stale_ticket(db, ticket_env)
    await db.commit()
    assert (
        await client.post(
            f"/api/escalation-flags/{ticket.id}/escalate", json=APPLY_PAYLOAD
        )
    ).status_code == 401
    await login_as(client, db, ticket_env.member_a)
    assert (
        await client.post(
            f"/api/escalation-flags/{ticket.id}/escalate", json=APPLY_PAYLOAD
        )
    ).status_code == 403


def test_audit_records_have_no_update_or_delete_path() -> None:
    """Principle VII audit-immutability, verified structurally: no service
    function anywhere deletes a record row, and in ticket_service the
    decision record is referenced ONLY by the governed `change_priority`
    creation path."""
    import app.services.escalation_service as svc
    import app.services.ticket_service as tsvc

    for module in (svc, tsvc):
        for _name, fn in inspect.getmembers(module, inspect.isfunction):
            try:
                source = inspect.getsource(fn)
            except (OSError, TypeError):  # builtins re-exported
                continue
            assert ".delete(" not in source, (
                f"{module.__name__}.{fn.__name__} deletes rows"
            )

    referencing = [
        name
        for name, fn in inspect.getmembers(tsvc, inspect.isfunction)
        if "EscalationDecisionRecord" in inspect.getsource(fn)
    ]
    assert referencing == ["change_priority"]


# --- POST /{ticket_id}/dismiss (T021 — US3) --------------------------------------------

DISMISS_PAYLOAD = {"risk_reason": "unanswered_question"}


async def test_dismiss_happy_path_records_who_what_when(
    client, db, ticket_env
) -> None:
    ticket = await _seed_question_ticket(db, ticket_env)
    await db.commit()
    await login_as(client, db, ticket_env.leader)

    res = await client.post(
        f"/api/escalation-flags/{ticket.id}/dismiss", json=DISMISS_PAYLOAD
    )
    assert res.status_code == 200, res.text
    assert res.json() == {
        "ticket_id": ticket.id,
        "risk_reason": "unanswered_question",
    }

    rows = await db.execute(
        select(EscalationDismissal).where(EscalationDismissal.ticket_id == ticket.id)
    )
    dismissals = list(rows.scalars())
    assert len(dismissals) == 1
    record = dismissals[0]
    assert record.risk_reason == RiskReason.unanswered_question
    assert record.dismissed_by == ticket_env.leader.id
    assert record.condition_fingerprint.startswith("question:")
    assert record.created_at is not None

    # FR-010 — the ticket itself is untouched by dismissal.
    fresh = await db.get(Ticket, ticket.id)
    assert fresh.status == TicketStatus.open
    assert fresh.priority == TicketPriority.medium

    # No history event (dismissal is advisory-surface state, not ticket state).
    rows = await db.execute(
        select(TicketHistory).where(
            TicketHistory.ticket_id == ticket.id,
            TicketHistory.event_type == HistoryEventType.priority_changed,
        )
    )
    assert rows.scalars().all() == []


async def test_dismiss_hides_flag_until_fingerprint_changes(
    client, db, ticket_env
) -> None:
    ticket = await _seed_question_ticket(db, ticket_env)
    await db.commit()
    await login_as(client, db, ticket_env.leader)

    res = await client.post(
        f"/api/escalation-flags/{ticket.id}/dismiss", json=DISMISS_PAYLOAD
    )
    assert res.status_code == 200

    after = (await client.get("/api/escalation-flags")).json()
    assert all(f["ticket_id"] != ticket.id for f in after["flags"])

    # The assignee answers; the creator asks a NEW question → fresh
    # fingerprint → the flag reappears (US3-2, FR-013).
    db.add(
        TicketComment(
            ticket_id=ticket.id,
            author_id=ticket_env.member_b.id,
            body="Fixed.",
            is_question=False,
        )
    )
    await _add_question(db, ticket, ticket_env.member_a)
    await db.commit()
    refreshed = (await client.get("/api/escalation-flags")).json()
    fresh_flag = next(
        (f for f in refreshed["flags"] if f["ticket_id"] == ticket.id), None
    )
    assert fresh_flag is not None
    assert fresh_flag["risk_reason"] == "unanswered_question"

    # Dismissing the new occurrence works (it is a different condition).
    res = await client.post(
        f"/api/escalation-flags/{ticket.id}/dismiss", json=DISMISS_PAYLOAD
    )
    assert res.status_code == 200
    rows = await db.execute(
        select(EscalationDismissal).where(EscalationDismissal.ticket_id == ticket.id)
    )
    assert len(rows.scalars().all()) == 2


async def test_stale_flag_reappears_after_status_change_resets_clock(
    client, db, ticket_env
) -> None:
    ticket = await make_stale_ticket(db, ticket_env)  # staleness flag
    await db.commit()
    await login_as(client, db, ticket_env.leader)
    assert any(
        f["ticket_id"] == ticket.id and f["risk_reason"] == "staleness"
        for f in (await client.get("/api/escalation-flags")).json()["flags"]
    )

    res = await client.post(
        f"/api/escalation-flags/{ticket.id}/dismiss",
        json={"risk_reason": "staleness"},
    )
    assert res.status_code == 200
    after = (await client.get("/api/escalation-flags")).json()
    assert all(f["ticket_id"] != ticket.id for f in after["flags"])

    # A status change resets the status clock → new fingerprint → fresh
    # flag (D9). The new activity itself is aged past the threshold, so the
    # ticket goes stale again under a DIFFERENT entered_status_at.
    ticket.status = TicketStatus.in_progress
    db.add(
        TicketHistory(
            ticket_id=ticket.id,
            event_type=HistoryEventType.status_changed,
            actor_id=ticket_env.member_b.id,
            from_status=TicketStatus.open,
            to_status=TicketStatus.in_progress,
            created_at=_days_ago(11),
        )
    )
    await db.commit()
    refreshed = (await client.get("/api/escalation-flags")).json()
    fresh_flag = next(
        (f for f in refreshed["flags"] if f["ticket_id"] == ticket.id), None
    )
    assert fresh_flag is not None
    assert fresh_flag["risk_reason"] == "staleness"


async def test_duplicate_dismissal_409_no_second_row(
    client, db, ticket_env
) -> None:
    ticket = await _seed_question_ticket(db, ticket_env)
    await db.commit()
    await login_as(client, db, ticket_env.leader)
    assert (
        await client.post(
            f"/api/escalation-flags/{ticket.id}/dismiss", json=DISMISS_PAYLOAD
        )
    ).status_code == 200

    res = await client.post(
        f"/api/escalation-flags/{ticket.id}/dismiss", json=DISMISS_PAYLOAD
    )
    assert res.status_code == 409
    rows = await db.execute(
        select(EscalationDismissal).where(EscalationDismissal.ticket_id == ticket.id)
    )
    assert len(rows.scalars().all()) == 1  # idempotent guard, no duplicate


async def test_dismiss_denied_member_403_out_of_scope_404(
    client, db, ticket_env
) -> None:
    ticket = await _seed_question_ticket(db, ticket_env)
    await db.commit()
    assert (
        await client.post(
            f"/api/escalation-flags/{ticket.id}/dismiss", json=DISMISS_PAYLOAD
        )
    ).status_code == 401

    await login_as(client, db, ticket_env.member_a)
    assert (
        await client.post(
            f"/api/escalation-flags/{ticket.id}/dismiss", json=DISMISS_PAYLOAD
        )
    ).status_code == 403

    await login_as(client, db, ticket_env.other_leader)
    assert (
        await client.post(
            f"/api/escalation-flags/{ticket.id}/dismiss", json=DISMISS_PAYLOAD
        )
    ).status_code == 404
    assert (
        await client.post("/api/escalation-flags/999999/dismiss", json=DISMISS_PAYLOAD)
    ).status_code == 404


# --- Summary scoping (T027 — US4) --------------------------------------------------------


async def test_summary_counts_scoped_in_and_out(
    client, db, ticket_env
) -> None:
    in_scope = await make_stale_ticket(db, ticket_env)  # Support member
    out_scope = await make_api_ticket(db, ticket_env)
    out_scope.created_by = ticket_env.requester.id  # Operations member
    await _age_ticket(db, out_scope, 20)
    await db.commit()

    db.add(
        EscalationDecisionRecord(
            ticket_id=in_scope.id,
            risk_reason=RiskReason.staleness,
            suggested_priority=TicketPriority.high,
            evaluation_layer=EvaluationLayer.rule_based,
            final_priority=TicketPriority.high,
            acted_by=ticket_env.leader.id,
        )
    )
    db.add(
        EscalationDecisionRecord(
            ticket_id=out_scope.id,
            risk_reason=RiskReason.staleness,
            suggested_priority=TicketPriority.high,
            evaluation_layer=EvaluationLayer.rule_based,
            final_priority=TicketPriority.high,
            acted_by=ticket_env.admin.id,
        )
    )
    db.add(
        EscalationDismissal(
            ticket_id=in_scope.id,
            risk_reason=RiskReason.unanswered_question,
            condition_fingerprint="question:1",
            dismissed_by=ticket_env.leader.id,
        )
    )
    await db.commit()

    await login_as(client, db, ticket_env.leader)  # Support leader → all
    body = (await client.get("/api/escalation-flags")).json()
    assert body["summary"]["applied"] == 2
    assert body["summary"]["dismissed"] == 1
    assert body["summary"]["active"] == 2

    await login_as(client, db, ticket_env.other_leader)  # ops scope only
    body = (await client.get("/api/escalation-flags")).json()
    assert body["summary"]["applied"] == 1  # only the out-of-scope ticket's
    assert body["summary"]["dismissed"] == 0
    assert all(f["ticket_id"] != in_scope.id for f in body["flags"])
