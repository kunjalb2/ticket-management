"""FastAPI application factory (T003)."""

from fastapi import FastAPI

from app.core.config import get_settings

from app.api import (
    assistant,
    auth,
    escalation,
    notifications,
    categories,
    dashboard,
    health,
    members,
    skill_profiles,
    teams,
    tickets,
    triage,
    users,
)


def create_app() -> FastAPI:
    # Feature 010 (FR-010): validate environment configuration at startup —
    # a malformed value must abort boot here, not fail on the first request.
    get_settings()
    app = FastAPI(title="Ticket Management API")
    app.include_router(auth.router)
    app.include_router(assistant.router)
    app.include_router(health.router)
    app.include_router(categories.router)
    app.include_router(teams.router)
    app.include_router(users.router)
    app.include_router(members.router)
    app.include_router(skill_profiles.router)
    # Feature 015: the triage router MUST precede the tickets router — its
    # GET /api/tickets/triage-insights would otherwise be swallowed by the
    # parametrized GET /api/tickets/{ticket_id} route (422 on int parse).
    app.include_router(triage.router)
    app.include_router(tickets.router)
    # Feature 016: own /api/escalation-flags prefix — no ordering dependency
    # on the parametrized tickets routes.
    app.include_router(escalation.router)
    app.include_router(notifications.router)
    app.include_router(dashboard.router)
    return app


app = create_app()
