import uuid

from pydantic import BaseModel


class DemonstrationPosition(BaseModel):
    key: str
    title: str
    statement: str
    limit: str


class DemonstrationParticipant(BaseModel):
    role_key: str
    slug: str
    display_name: str | None
    description: str | None
    status: str | None
    agent_id: uuid.UUID | None
    task: str | None
    model_profile_id: uuid.UUID | None
    model_profile_version: int | None
    provider_key: str | None
    model_key: str | None
    planned_profile_id: uuid.UUID | None
    planned_profile_version: int | None


class DemonstrationRun(BaseModel):
    id: uuid.UUID
    status: str
    title: str
    objective: str
    correlation_id: uuid.UUID | None
    failure_reason: str | None
    review_decision: str | None
    result_summary: dict | None


class DemonstrationResponse(BaseModel):
    scenario_id: uuid.UUID
    scenario_version: int
    programme_slug: str
    programme_title: str
    project_slug: str
    project_title: str
    question_id: uuid.UUID
    question_slug: str
    question_title: str
    question_description: str
    run: DemonstrationRun | None
    positions: list[DemonstrationPosition]
    participants: list[DemonstrationParticipant]
    notices: list[str]
