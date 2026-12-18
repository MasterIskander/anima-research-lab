import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class StepAgentSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    display_name: str


class StepRoleSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role_key: str
    version: int
    title: str


class RunStepResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    run_id: uuid.UUID
    sequence: int
    phase: str
    role_key: str
    agent_id: uuid.UUID
    role_id: uuid.UUID
    role_version: int
    model_profile_id: uuid.UUID
    model_profile_version: int
    provider_key: str
    model_key: str
    status: str
    input_payload: dict
    output_payload: dict | None
    output_schema_version: int | None
    execution_metadata: dict
    error_code: str | None
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    agent: StepAgentSummary
    role: StepRoleSummary


class RunStepListResponse(BaseModel):
    items: list[RunStepResponse]
