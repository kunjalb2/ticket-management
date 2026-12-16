"""Import all models so Base.metadata is fully populated for Alembic/tests."""

from app.models.assistant import AssistantMessage, AssistantPendingAction
from app.models.auth_models import LoginAttempt, Session
from app.models.escalation import EscalationDecisionRecord, EscalationDismissal
from app.models.category import Category
from app.models.notification import Notification
from app.models.skill_profile import SkillProfile
from app.models.team import Team
from app.models.team_leader import TeamLeader
from app.models.ticket import Ticket
from app.models.ticket_comment import TicketComment
from app.models.ticket_history import TicketHistory
from app.models.triage_suggestion_outcome import TriageSuggestionOutcome
from app.models.user import User
from app.models.user_history import UserHistory

__all__ = [
    "User",
    "UserHistory",
    "Team",
    "TeamLeader",
    "Category",
    "SkillProfile",
    "Ticket",
    "TicketHistory",
    "TicketComment",
    "Notification",
    "TriageSuggestionOutcome",
    "Session",
    "LoginAttempt",
    "AssistantMessage",
    "AssistantPendingAction",
    "EscalationDismissal",
    "EscalationDecisionRecord",
]
