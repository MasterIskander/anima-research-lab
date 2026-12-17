import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.domain.registry import ProgrammeStatus, ProjectStatus


class ProgrammeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    title: str
    description: str
    status: ProgrammeStatus
    created_at: datetime
    updated_at: datetime


class ProgrammeListResponse(BaseModel):
    items: list[ProgrammeResponse]


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    programme_id: uuid.UUID
    slug: str
    title: str
    description: str
    status: ProjectStatus
    created_at: datetime
    updated_at: datetime


class ProjectListResponse(BaseModel):
    items: list[ProjectResponse] = Field(default_factory=list)
