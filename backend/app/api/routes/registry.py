import uuid

from fastapi import APIRouter, HTTPException, status

from app.api.dependencies import SessionDep
from app.api.schemas.registry import (
    ProgrammeListResponse,
    ProgrammeResponse,
    ProjectListResponse,
    ProjectResponse,
)
from app.application.registry import (
    get_programme,
    get_project,
    list_programmes,
    list_projects,
)


programmes_router = APIRouter(prefix="/api/v1", tags=["programmes"])
projects_router = APIRouter(prefix="/api/v1", tags=["projects"])


@programmes_router.get("/programmes", response_model=ProgrammeListResponse)
def read_programmes(session: SessionDep) -> ProgrammeListResponse:
    programmes = list_programmes(session)
    return ProgrammeListResponse(
        items=[ProgrammeResponse.model_validate(programme) for programme in programmes]
    )


@programmes_router.get("/programmes/{programme_id}", response_model=ProgrammeResponse)
def read_programme(programme_id: uuid.UUID, session: SessionDep) -> ProgrammeResponse:
    programme = get_programme(session, programme_id)
    if programme is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research programme not found",
        )
    return ProgrammeResponse.model_validate(programme)


@projects_router.get("/projects", response_model=ProjectListResponse)
def read_projects(session: SessionDep) -> ProjectListResponse:
    projects = list_projects(session)
    return ProjectListResponse(
        items=[ProjectResponse.model_validate(project) for project in projects]
    )


@projects_router.get("/projects/{project_id}", response_model=ProjectResponse)
def read_project(project_id: uuid.UUID, session: SessionDep) -> ProjectResponse:
    project = get_project(session, project_id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research project not found",
        )
    return ProjectResponse.model_validate(project)
