"""Health contract tests (feature 011 — contracts/health-endpoint.md, FR-009).

The health endpoint is the deployment's backend readiness signal: unauthenticated
(probes must not depend on session state) and data-free (liveness only, no DB
ping — research D3).
"""


async def test_health_returns_ok(client) -> None:
    res = await client.get("/api/health")
    assert res.status_code == 200


async def test_health_payload_is_exact_literal(client) -> None:
    res = await client.get("/api/health")
    assert res.json() == {"status": "ok"}


async def test_health_requires_no_auth(client) -> None:
    # No cookies, no session — a bare probe must succeed (unauthenticated by
    # design so container healthchecks cannot fail on session handling).
    res = await client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"
