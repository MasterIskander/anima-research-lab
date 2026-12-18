import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.api.schemas.registry import HypothesisQuestion
from app.domain.events import ActorType
from app.domain.runs import RunStatus


class RunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    question_id: uuid.UUID
    title: str
    objective: str
    status: RunStatus
    created_at: datetime
    updated_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    created_by_type: ActorType
    created_by_id: str | None
    correlation_id: uuid.UUID | None
    failure_reason: str | None
    proposed_plan: dict | None
    approved_plan: dict | None
    result_summary: dict | None
    execution_metadata: dict | None
    question: HypothesisQuestion


class RunListResponse(BaseModel):
    items: list[RunResponse]
