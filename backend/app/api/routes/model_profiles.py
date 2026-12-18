import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from app.api.dependencies import SessionDep
from app.api.schemas.model_profiles import ModelProfileListResponse, ModelProfileResponse
from app.application.model_profiles import get_model_profile, list_model_profiles
from app.domain.model_profiles import ProfileStatus
from app.infrastructure.models import Agent


router = APIRouter(prefix="/api/v1", tags=["model-profiles"])

LimitQuery = Annotated[int | None, Query(ge=1, le=100)]
OffsetQuery = Annotated[int, Query(ge=0)]
KeyQuery = Annotated[str | None, Query(min_length=1, max_length=80)]


@router.get(
    "/model-profiles",
    response_model=ModelProfileListResponse,
    summary="List model profiles",
    description=(
        "Technical configurations for registered agents. A profile is not an agent, "
        "not a role, and it does not mean research is running."
    ),
)
def read_model_profiles(
    session: SessionDep,
    agent_id: uuid.UUID | None = None,
    provider_key: KeyQuery = None,
    profile_status: ProfileStatus | None = Query(default=None, alias="status"),
    profile_key: KeyQuery = None,
    limit: LimitQuery = None,
    offset: OffsetQuery = 0,
) -> ModelProfileListResponse:
    profiles = list_model_profiles(
        session,
        agent_id=agent_id,
        provider_key=provider_key,
        status=profile_status,
        profile_key=profile_key,
        limit=limit,
        offset=offset,
    )
    return ModelProfileListResponse(
        items=[ModelProfileResponse.model_validate(profile) for profile in profiles]
    )


@router.get(
    "/model-profiles/{profile_id}",
    response_model=ModelProfileResponse,
    summary="Read one model profile version",
)
def read_model_profile(profile_id: uuid.UUID, session: SessionDep) -> ModelProfileResponse:
    profile = get_model_profile(session, profile_id)
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model profile not found")
    return ModelProfileResponse.model_validate(profile)


@router.get(
    "/agents/{agent_id}/model-profiles",
    response_model=ModelProfileListResponse,
    summary="List model profiles for one agent",
)
def read_agent_model_profiles(
    agent_id: uuid.UUID,
    session: SessionDep,
    provider_key: KeyQuery = None,
    profile_status: ProfileStatus | None = Query(default=None, alias="status"),
    profile_key: KeyQuery = None,
    limit: LimitQuery = None,
    offset: OffsetQuery = 0,
) -> ModelProfileListResponse:
    if session.get(Agent, agent_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    profiles = list_model_profiles(
        session,
        agent_id=agent_id,
        provider_key=provider_key,
        status=profile_status,
        profile_key=profile_key,
        limit=limit,
        offset=offset,
    )
    return ModelProfileListResponse(
        items=[ModelProfileResponse.model_validate(profile) for profile in profiles]
    )
