import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from app.api.dependencies import SessionDep
from app.api.schemas.agents import (
    AgentListResponse,
    AgentResponse,
    RoleListResponse,
    RoleResponse,
)
from app.application.agents import get_agent, get_role, list_agents, list_roles
from app.domain.agents import AgentStatus, AgentType, RoleStatus


router = APIRouter(prefix="/api/v1", tags=["agents"])

LimitQuery = Annotated[int | None, Query(ge=1, le=100)]
OffsetQuery = Annotated[int, Query(ge=0)]


@router.get(
    "/agents",
    response_model=AgentListResponse,
    summary="List research agents",
    description=(
        "Registered laboratory participants. The registry starts empty. "
        "A role is not an agent, and this list does not include model providers."
    ),
)
def read_agents(
    session: SessionDep,
    agent_type: AgentType | None = None,
    agent_status: AgentStatus | None = Query(default=None, alias="status"),
    limit: LimitQuery = None,
    offset: OffsetQuery = 0,
) -> AgentListResponse:
    agents = list_agents(
        session,
        agent_type=agent_type,
        status=agent_status,
        limit=limit,
        offset=offset,
    )
    return AgentListResponse(items=[AgentResponse.model_validate(agent) for agent in agents])


@router.get("/agents/{agent_id}", response_model=AgentResponse, summary="Read a research agent")
def read_agent(agent_id: uuid.UUID, session: SessionDep) -> AgentResponse:
    agent = get_agent(session, agent_id)
    if agent is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    return AgentResponse.model_validate(agent)


@router.get(
    "/agents/{agent_id}/roles",
    response_model=AgentResponse,
    summary="Read an agent with role assignments",
)
def read_agent_roles(agent_id: uuid.UUID, session: SessionDep) -> AgentResponse:
    agent = get_agent(session, agent_id)
    if agent is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    return AgentResponse.model_validate(agent)


@router.get(
    "/roles",
    response_model=RoleListResponse,
    summary="List agent role definitions",
    description="Versioned research functions. A role definition is not an agent instance.",
)
def read_roles(
    session: SessionDep,
    role_key: Annotated[str | None, Query(min_length=1, max_length=80)] = None,
    role_status: RoleStatus | None = Query(default=None, alias="status"),
    version: Annotated[int | None, Query(ge=1)] = None,
    limit: LimitQuery = None,
    offset: OffsetQuery = 0,
) -> RoleListResponse:
    roles = list_roles(
        session,
        role_key=role_key,
        status=role_status,
        version=version,
        limit=limit,
        offset=offset,
    )
    return RoleListResponse(items=[RoleResponse.model_validate(role) for role in roles])


@router.get("/roles/{role_id}", response_model=RoleResponse, summary="Read a role version")
def read_role(role_id: uuid.UUID, session: SessionDep) -> RoleResponse:
    role = get_role(session, role_id)
    if role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent role not found")
    return RoleResponse.model_validate(role)


@router.get(
    "/roles/{role_id}/agents",
    response_model=RoleResponse,
    summary="Read a role version with assigned agents",
)
def read_role_agents(role_id: uuid.UUID, session: SessionDep) -> RoleResponse:
    role = get_role(session, role_id)
    if role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent role not found")
    return RoleResponse.model_validate(role)
