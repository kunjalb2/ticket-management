# Contract: GET /api/health

Feature: 011-docker-deployment | Status: proposed (to be implemented in this feature)

## Purpose

Truthful readiness/liveness signal for the backend component (spec FR-009) used by
the deployment's health machinery and by operators. This is the **only** API change
in this feature.

## Request

- `GET /api/health`
- No authentication required (intentional: probes must not depend on session state;
  the endpoint carries no data).
- No parameters.

## Response

`200 OK`, body defined by a Pydantic v2 response model (single source of the
OpenAPI contract, constitution II/IV):

```json
{ "status": "ok" }
```

| Field | Type | Value |
|---|---|---|
| `status` | string (Literal) | `"ok"` |

Failure semantics: if the process cannot serve (config invalid, server not up),
the container itself is unhealthy — the endpoint does not need error variants;
any non-200 from the endpoint is a probe failure by definition.

## Non-goals

- No database ping (research D3: liveness stays process-truth; DB readiness lives
  in the db service's own healthcheck).
- No version/build metadata fields (YAGNI — add only if a real need appears).

## Downstream obligations (constitution gates)

1. Tests first: `backend/tests/integration/test_health.py` — happy path (200 +
   exact payload) and route registration, written before implementation.
2. OpenAPI: after implementing, restart backend and run `npm run generate-api`
   so `src/api/schema.d.ts` includes the new path (CLAUDE.md workflow, even though
   no frontend code consumes it).
