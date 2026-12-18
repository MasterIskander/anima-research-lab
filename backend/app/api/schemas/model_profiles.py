import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.api.schemas.agents import AgentSummary
from app.domain.model_profiles import ProfileStatus


class ModelProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    agent_id: uuid.UUID
    profile_key: str
    version: int
    provider_key: str
    model_key: str
    display_name: str
    description: str | None
    configuration: dict
    status: ProfileStatus
    is_default: bool
    created_at: datetime
    updated_at: datetime
    agent: AgentSummary


class ModelProfileListResponse(BaseModel):
    items: list[ModelProfileResponse] = Field(default_factory=list)
