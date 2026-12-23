from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.domain.events import ActorType
from app.domain.runs import ReviewDecision, RunStatus

_EVENT_TYPE = r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*){2,}$"
_SAFE_ID = r"^[A-Za-z0-9][A-Za-z0-9._:+/-]{0,199}$"
_TOKEN = r"^[a-z][a-z0-9_]{0,39}$"
_PROVIDER = r"^[a-z][a-z0-9_-]{0,79}$"
_MODEL = r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$"
_REASON = r"^[a-z][a-z0-9_]{0,79}$"


class StreamEvent(BaseModel):
    """Public-safe SSE projection of one ledger row. Missing fields stay absent."""

    model_config = ConfigDict(extra="forbid", strict=True)

    id: UUID
    event_type: str = Field(min_length=5, max_length=120, pattern=_EVENT_TYPE)
    occurred_at: datetime
    recorded_at: datetime
    actor_type: ActorType
    actor_id: str | None = Field(default=None, min_length=1, max_length=200, pattern=_SAFE_ID)
    step_id: UUID | None = None
    sequence: int | None = Field(default=None, ge=1)
    phase: str | None = Field(default=None, min_length=1, max_length=40, pattern=_TOKEN)
    provider_key: str | None = Field(default=None, min_length=1, max_length=80, pattern=_PROVIDER)
    model_key: str | None = Field(default=None, min_length=1, max_length=80, pattern=_MODEL)
    profile_version: int | None = Field(default=None, ge=1)
    step_count: int | None = Field(default=None, ge=0)
    reason: str | None = Field(default=None, min_length=1, max_length=80, pattern=_REASON)
    from_status: RunStatus | None = None
    to_status: RunStatus | None = None
    review_decision: ReviewDecision | None = None
    reviewer_id: str | None = Field(default=None, min_length=1, max_length=200, pattern=_SAFE_ID)


STREAM_EVENT_NAME: Literal["research_event"] = "research_event"
