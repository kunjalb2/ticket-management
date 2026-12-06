"""Health response schema (feature 011 — contracts/health-endpoint.md).

Pydantic v2 model, single source of the OpenAPI contract for the deployment
readiness signal (constitution II/IV).
"""

from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: Literal["ok"]
