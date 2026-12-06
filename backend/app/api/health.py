"""Health endpoint (feature 011 — contracts/health-endpoint.md, FR-009).

Unauthenticated by design: probes must not depend on session state, and the
payload carries no data. Liveness only — no DB ping (research D3); database
readiness lives in the db service's own healthcheck in the deployment.
"""

from fastapi import APIRouter

from app.schemas.health import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/api/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(status="ok")
