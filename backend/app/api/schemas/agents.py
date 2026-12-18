import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.domain.agents import AgentStatus, AgentType, RoleStatus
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
    status: AgentStatus
    created_at: datetime
    updated_at: datetime
    assignments: list[RoleAssignmentItem] = Field(default_factory=list)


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
