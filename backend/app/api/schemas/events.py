import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.domain.events import ActorType


class EventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    event_type: str
    schema_version: int
    occurred_at: datetime
    recorded_at: datetime
    actor_type: ActorType
    actor_id: str | None
    subject_type: str
    subject_id: uuid.UUID | None
    correlation_id: uuid.UUID | None
    causation_id: uuid.UUID | None
    payload: dict[str, Any]


class EventListResponse(BaseModel):
    items: list[EventResponse]


class EventCountResponse(BaseModel):
    count: int
