import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import OperatorDep, SessionDep
from app.api.schemas.agents import (
    AgentCreateRequest,
    AgentListResponse,
    AgentProfileSummary,
    AgentResponse,
    AgentUpdateRequest,
    RoleListResponse,
    RoleResponse,
)
from app.application.agents import (
    change_managed_agent_status,
    create_managed_agent,
    get_agent,
    get_role,
    list_agents,
    list_roles,
    update_managed_agent,
)
from app.domain.agents import AgentRegistryError, AgentStatus, AgentType, RoleStatus
from app.domain.model_profiles import ProfileStatus
from app.infrastructure.models import Agent


router = APIRouter(prefix="/api/v1", tags=["agents"])

LimitQuery = Annotated[int | None, Query(ge=1, le=100)]
OffsetQuery = Annotated[int, Query(ge=0)]
OPERATOR_ACTOR_ID = "laboratory-operator"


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
    return AgentListResponse(items=[_agent_response(agent) for agent in agents])


@router.post(
    "/agents",
    response_model=AgentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a laboratory agent",
)
def create_agent(
    payload: AgentCreateRequest,
    session: SessionDep,
    _operator: OperatorDep,
) -> AgentResponse:
    try:
        agent = create_managed_agent(
            session,
            display_name=payload.display_name,
            description=payload.description,
            role_id=payload.role_id,
            slug=payload.slug,
            model_profile_id=payload.model_profile_id,
            occurred_at=datetime.now(UTC),
            actor_type="human",
            actor_id=OPERATOR_ACTOR_ID,
        )
        session.commit()
    except AgentRegistryError as exc:
        session.rollback()
        raise _http_error(exc) from exc
    loaded = get_agent(session, agent.id)
    if loaded is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    return _agent_response(loaded)


@router.get("/agents/{agent_id}", response_model=AgentResponse, summary="Read a research agent")
def read_agent(agent_id: uuid.UUID, session: SessionDep) -> AgentResponse:
    agent = get_agent(session, agent_id)
    if agent is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    return _agent_response(agent)


@router.patch(
    "/agents/{agent_id}",
    response_model=AgentResponse,
    summary="Update a laboratory agent",
)
def update_agent_route(
    agent_id: uuid.UUID,
    payload: AgentUpdateRequest,
    session: SessionDep,
    _operator: OperatorDep,
) -> AgentResponse:
    if (
        payload.display_name is None
        and payload.description is None
        and payload.role_id is None
        and "model_profile_id" not in payload.model_fields_set
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="An agent update must name a field",
        )
    try:
        agent = update_managed_agent(
            session,
            agent_id=agent_id,
            display_name=payload.display_name,
            description=payload.description,
            role_id=payload.role_id,
            model_profile_id=payload.model_profile_id,
            profile_specified="model_profile_id" in payload.model_fields_set,
            occurred_at=datetime.now(UTC),
            actor_type="human",
            actor_id=OPERATOR_ACTOR_ID,
        )
        session.commit()
    except AgentRegistryError as exc:
        session.rollback()
        raise _http_error(exc) from exc
    return _agent_response(agent)


@router.post(
    "/agents/{agent_id}/deactivate",
    response_model=AgentResponse,
    summary="Deactivate a laboratory agent",
)
def deactivate_agent(
    agent_id: uuid.UUID,
    session: SessionDep,
    _operator: OperatorDep,
) -> AgentResponse:
    return _change_status(session, agent_id, AgentStatus.DISABLED)


@router.post(
    "/agents/{agent_id}/activate",
    response_model=AgentResponse,
    summary="Activate a laboratory agent",
)
def activate_agent(
    agent_id: uuid.UUID,
    session: SessionDep,
    _operator: OperatorDep,
) -> AgentResponse:
    return _change_status(session, agent_id, AgentStatus.ACTIVE)


@router.get(
    "/agents/{agent_id}/roles",
    response_model=AgentResponse,
    summary="Read an agent with role assignments",
)
def read_agent_roles(agent_id: uuid.UUID, session: SessionDep) -> AgentResponse:
    agent = get_agent(session, agent_id)
    if agent is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    return _agent_response(agent)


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


def _change_status(session: Session, agent_id: uuid.UUID, target: AgentStatus) -> AgentResponse:
    try:
        agent = change_managed_agent_status(
            session,
            agent_id=agent_id,
            status=target,
            occurred_at=datetime.now(UTC),
            actor_type="human",
            actor_id=OPERATOR_ACTOR_ID,
        )
        session.commit()
    except AgentRegistryError as exc:
        session.rollback()
        raise _http_error(exc) from exc
    return _agent_response(agent)


def _agent_response(agent: Agent) -> AgentResponse:
    payload = AgentResponse.model_validate(agent)
    default = next(
        (
            profile
            for profile in agent.model_profiles
            if profile.is_default and profile.status == ProfileStatus.ACTIVE
        ),
        None,
    )
    if default is None:
        return payload
    return payload.model_copy(
        update={
            "default_model_profile": AgentProfileSummary(
                id=default.id,
                display_name=default.display_name,
                provider_key=default.provider_key,
                model_key=default.model_key,
                version=default.version,
                is_default=default.is_default,
            )
        }
    )


def _http_error(exc: AgentRegistryError) -> HTTPException:
    detail = str(exc)
    if detail in {"Agent not found", "Agent role not found"}:
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail)
    if "system agent" in detail or "reserved" in detail:
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)
    if "already exists" in detail:
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)
