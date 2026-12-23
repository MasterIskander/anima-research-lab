import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.domain.agents import AgentOrigin, AgentStatus, AgentType, RoleStatus
from app.domain.events import ActorType


class RoleSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role_key: str
    version: int
    title: str
    status: RoleStatus


class AgentSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    display_name: str
    agent_type: AgentType
    status: AgentStatus


class AgentProfileSummary(BaseModel):
    id: uuid.UUID
    display_name: str
    provider_key: str
    model_key: str
    version: int
    is_default: bool


class RoleAssignmentItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    assigned_at: datetime
    revoked_at: datetime | None
    assigned_by_type: ActorType
    assigned_by_id: str | None
    role: RoleSummary


class AgentAssignmentItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    assigned_at: datetime
    revoked_at: datetime | None
    assigned_by_type: ActorType
    assigned_by_id: str | None
    agent: AgentSummary


class AgentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    display_name: str
    description: str | None
    agent_type: AgentType
    origin: AgentOrigin
    status: AgentStatus
    created_at: datetime
    updated_at: datetime
    assignments: list[RoleAssignmentItem] = Field(default_factory=list)
    default_model_profile: AgentProfileSummary | None = None


class AgentListResponse(BaseModel):
    items: list[AgentResponse]


class RoleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role_key: str
    version: int
    title: str
    description: str
    responsibilities: list[str]
    constraints: list[str]
    status: RoleStatus
    created_at: datetime
    assignments: list[AgentAssignmentItem] = Field(default_factory=list)


class RoleListResponse(BaseModel):
    items: list[RoleResponse]


class AgentCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=8000)
    role_id: uuid.UUID
    model_profile_id: uuid.UUID | None = None
    slug: str | None = Field(default=None, min_length=1, max_length=120)


class AgentUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=8000)
    role_id: uuid.UUID | None = None
    model_profile_id: uuid.UUID | None = None
