"""UserHistory schemas (feature 007 — data-model.md, contracts/api.md)."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, model_validator


class UserHistoryItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    actor_id: int
    actor_name: str | None = None
    event_type: str
    detail: dict[str, Any]
    created_at: datetime

    @model_validator(mode="before")
    @classmethod
    def populate_actor_name(cls, data: Any) -> Any:
        if hasattr(data, "actor") and data.actor is not None:
            # When validating from ORM model
            return {
                "id": data.id,
                "user_id": data.user_id,
                "actor_id": data.actor_id,
                "actor_name": getattr(data.actor, "full_name", None),
                "event_type": data.event_type,
                "detail": data.detail,
                "created_at": data.created_at,
            }
        return data
