"""Comment service rule unit tests (feature 008 — T009/T018).

Posting rules: visibility delegation, trim/blank/length, the single-transaction
audit-history entry (`commented`), and chronological listing. Q&A framing
(awaiting-response computation) lives in TestAwaitingResponse (T018).
"""

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import select

from app.models.ticket_history import HistoryEventType, TicketHistory
from app.schemas.comment import CommentCreate
from app.services import comment_service
from tests.conftest import make_ticket  # noqa: F401 — fixture import


async def _assigned_ticket(db, ticket_env):
    """Ticket created by `requester`, assigned to `member_a` (support)."""
    ticket = await make_ticket(db, ticket_env.requester, ticket_env.category_open)
    ticket.assigned_to = ticket_env.member_a.id
    await db.commit()
    return ticket


# --- Validation (FR-007/FR-008) ------------------------------------------------


def test_blank_body_rejected_at_schema_edge() -> None:
    with pytest.raises(ValidationError):
        CommentCreate(body="   ")


def test_overlong_body_rejected_at_schema_edge() -> None:
    with pytest.raises(ValidationError):
        CommentCreate(body="x" * 5001)


def test_body_is_trimmed_at_schema_edge() -> None:
    assert CommentCreate(body="  padded question  ").body == "padded question"


# --- Visibility (FR-002, research D11) ------------------------------------------


async def test_post_unknown_ticket_404(db, ticket_env) -> None:
    with pytest.raises(HTTPException) as excinfo:
        await comment_service.post_comment(
            db, ticket_env.member_a, 99999, CommentCreate(body="hello")
        )
    assert excinfo.value.status_code == 404


async def test_post_without_view_access_403(db, ticket_env) -> None:
    ticket = await _assigned_ticket(db, ticket_env)
    with pytest.raises(HTTPException) as excinfo:
        await comment_service.post_comment(
            db, ticket_env.member_b, ticket.id, CommentCreate(body="hello")
        )
    assert excinfo.value.status_code == 403


async def test_list_without_view_access_403(db, ticket_env) -> None:
    ticket = await _assigned_ticket(db, ticket_env)
    with pytest.raises(HTTPException) as excinfo:
        await comment_service.list_comments(db, ticket_env.member_b, ticket.id)
    assert excinfo.value.status_code == 403


# --- Posting: allowed roles + trim + history entry -------------------------------


async def test_post_trims_and_persists(db, ticket_env) -> None:
    ticket = await _assigned_ticket(db, ticket_env)
    comment = await comment_service.post_comment(
        db, ticket_env.member_a, ticket.id, CommentCreate(body="  need OS info  ")
    )
    assert comment.body == "need OS info"
    assert comment.author_id == ticket_env.member_a.id
    assert comment.is_question is False
    assert comment.created_at is not None


async def test_post_every_viewing_role_can_comment(db, ticket_env) -> None:
    """FR-001: creator, assignee, scoped leader, support leader, super admin."""
    ticket = await _assigned_ticket(db, ticket_env)
    for viewer in (
        ticket_env.requester,  # creator
        ticket_env.member_a,  # assignee
        ticket_env.other_leader,  # leader of creator's team
        ticket_env.leader,  # Support Team Leader
        ticket_env.admin,  # super admin
    ):
        comment = await comment_service.post_comment(
            db, viewer, ticket.id, CommentCreate(body=f"from {viewer.role.value}")
        )
        assert comment.author_id == viewer.id


async def test_post_writes_single_commented_history_entry(db, ticket_env) -> None:
    ticket = await _assigned_ticket(db, ticket_env)
    comment = await comment_service.post_comment(
        db, ticket_env.member_a, ticket.id, CommentCreate(body="status update")
    )
    entries = (
        (
            await db.execute(
                select(TicketHistory).where(TicketHistory.ticket_id == ticket.id)
            )
        )
        .scalars()
        .all()
    )
    commented = [e for e in entries if e.event_type is HistoryEventType.commented]
    assert len(commented) == 1
    entry = commented[0]
    assert entry.actor_id == ticket_env.member_a.id
    assert entry.from_status is None
    assert entry.to_status is None
    assert entry.previous_assignee_id is None
    assert entry.new_assignee_id is None
    assert entry.detail == {"comment_id": comment.id}


# --- Listing (FR-005, research D9) ------------------------------------------------


async def test_list_chronological_ascending_with_author(db, ticket_env) -> None:
    ticket = await _assigned_ticket(db, ticket_env)
    first = await comment_service.post_comment(
        db, ticket_env.member_a, ticket.id, CommentCreate(body="first")
    )
    second = await comment_service.post_comment(
        db, ticket_env.requester, ticket.id, CommentCreate(body="second")
    )
    thread = await comment_service.list_comments(db, ticket_env.admin, ticket.id)
    assert [c.id for c in thread] == [first.id, second.id]
    # Author eagerly loaded (no MissingGreenlet on attribute access).
    assert thread[0].author.full_name == ticket_env.member_a.full_name
    assert thread[1].author.full_name == ticket_env.requester.full_name


async def test_list_empty_thread_returns_empty_list(db, ticket_env) -> None:
    ticket = await _assigned_ticket(db, ticket_env)
    assert await comment_service.list_comments(db, ticket_env.admin, ticket.id) == []


# --- Q&A framing: awaiting-response computation (T018, FR-013..016) --------------


from app.models.ticket import Ticket
from app.models.ticket_comment import TicketComment


def _q(author_id: int, cid: int, is_question: bool = True) -> TicketComment:
    return TicketComment(
        id=cid, ticket_id=1, author_id=author_id, body="c", is_question=is_question
    )


def _ticket(creator_id: int, assignee_id: int | None) -> Ticket:
    return Ticket(id=1, created_by=creator_id, assigned_to=assignee_id)


class TestAwaitingResponse:
    """compute_awaiting_response: respondent = creator, or assignee when the
    creator asked; a respondent reply (any comment) after the question clears
    it; leaders never clear; unassigned creator-question → never awaiting."""

    def test_no_questions_not_awaiting(self, ticket_env) -> None:
        comments = [_q(ticket_env.member_a.id, 1, is_question=False)]
        assert comment_service.compute_awaiting_response(
            comments, _ticket(ticket_env.requester.id, ticket_env.member_a.id)
        ) is False

    def test_support_question_awaiting_creator(self, ticket_env) -> None:
        comments = [_q(ticket_env.member_a.id, 1)]
        assert comment_service.compute_awaiting_response(
            comments, _ticket(ticket_env.requester.id, ticket_env.member_a.id)
        ) is True

    def test_creator_plain_comment_clears(self, ticket_env) -> None:
        comments = [
            _q(ticket_env.member_a.id, 1),
            _q(ticket_env.requester.id, 2, is_question=False),
        ]
        assert comment_service.compute_awaiting_response(
            comments, _ticket(ticket_env.requester.id, ticket_env.member_a.id)
        ) is False

    def test_bystander_reply_does_not_clear(self, ticket_env) -> None:
        comments = [
            _q(ticket_env.member_a.id, 1),
            _q(ticket_env.other_leader.id, 2, is_question=False),
        ]
        assert comment_service.compute_awaiting_response(
            comments, _ticket(ticket_env.requester.id, ticket_env.member_a.id)
        ) is True

    def test_creator_question_expects_assignee(self, ticket_env) -> None:
        comments = [
            _q(ticket_env.requester.id, 1),
            _q(ticket_env.other_leader.id, 2, is_question=False),
        ]
        # Leader's comment does not clear — respondent is the assignee.
        assert comment_service.compute_awaiting_response(
            comments, _ticket(ticket_env.requester.id, ticket_env.member_a.id)
        ) is True

    def test_assignee_reply_clears_creator_question(self, ticket_env) -> None:
        comments = [
            _q(ticket_env.requester.id, 1),
            _q(ticket_env.member_a.id, 2, is_question=False),
        ]
        assert comment_service.compute_awaiting_response(
            comments, _ticket(ticket_env.requester.id, ticket_env.member_a.id)
        ) is False

    def test_creator_question_unassigned_never_awaiting(self, ticket_env) -> None:
        comments = [_q(ticket_env.requester.id, 1)]
        assert comment_service.compute_awaiting_response(
            comments, _ticket(ticket_env.requester.id, None)
        ) is False

    def test_comment_before_question_does_not_clear(self, ticket_env) -> None:
        """Strict (created_at, id) 'after' ordering: an earlier comment by the
        respondent (same timestamps here, lower id) is not an answer."""
        comments = [
            _q(ticket_env.requester.id, 1, is_question=False),
            _q(ticket_env.member_a.id, 2),
        ]
        # Make created_at identical so id decides.
        for c in comments:
            c.created_at = c.created_at or None
        assert comment_service.compute_awaiting_response(
            comments, _ticket(ticket_env.requester.id, ticket_env.member_a.id)
        ) is True

    def test_multiple_questions_all_must_be_answered(self, ticket_env) -> None:
        # Q1 by support (respondent: creator) is answered by comment 3;
        # Q2 by the creator (respondent: assignee) has no reply yet.
        comments = [
            _q(ticket_env.member_a.id, 1),
            _q(ticket_env.requester.id, 2),
            _q(ticket_env.requester.id, 3, is_question=False),
        ]
        assert comment_service.compute_awaiting_response(
            comments, _ticket(ticket_env.requester.id, ticket_env.member_a.id)
        ) is True

    def test_multiple_questions_clear_when_each_answered(self, ticket_env) -> None:
        comments = [
            _q(ticket_env.member_a.id, 1),  # respondent: creator
            _q(ticket_env.requester.id, 2),  # respondent: assignee
            _q(ticket_env.requester.id, 3, is_question=False),  # answers Q1
            _q(ticket_env.member_a.id, 4, is_question=False),  # answers Q2
        ]
        assert comment_service.compute_awaiting_response(
            comments, _ticket(ticket_env.requester.id, ticket_env.member_a.id)
        ) is False
