import uuid

from fastapi import APIRouter, HTTPException, Query, status

from app.api.dependencies import SessionDep
from app.api.schemas.registry import (
    ProgrammeListResponse,
    ProgrammeResponse,
    ProjectListResponse,
    ProjectResponse,
    QuestionListResponse,
    QuestionResponse,
)
from app.application.registry import (
    get_programme,
    get_project,
    get_question,
    list_programmes,
    list_projects,
    list_questions,
)
from app.domain.registry import QuestionStatus


programmes_router = APIRouter(prefix="/api/v1", tags=["programmes"])
projects_router = APIRouter(prefix="/api/v1", tags=["projects"])
questions_router = APIRouter(prefix="/api/v1", tags=["questions"])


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


@projects_router.get(
    "/projects/{project_id}/questions",
    response_model=QuestionListResponse,
    summary="List questions for a research project",
)
def read_project_questions(
    project_id: uuid.UUID,
    session: SessionDep,
    question_status: QuestionStatus | None = Query(default=None, alias="status"),
) -> QuestionListResponse:
    if get_project(session, project_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research project not found",
        )
    questions = list_questions(session, project_id=project_id, status=question_status)
    return QuestionListResponse(
        items=[QuestionResponse.model_validate(question) for question in questions]
    )


@questions_router.get(
    "/questions",
    response_model=QuestionListResponse,
    summary="List research questions",
    description="Optional filters: project_id and status.",
)
def read_questions(
    session: SessionDep,
    project_id: uuid.UUID | None = None,
    question_status: QuestionStatus | None = Query(default=None, alias="status"),
) -> QuestionListResponse:
    questions = list_questions(session, project_id=project_id, status=question_status)
    return QuestionListResponse(
        items=[QuestionResponse.model_validate(question) for question in questions]
    )


@questions_router.get(
    "/questions/{question_id}",
    response_model=QuestionResponse,
    summary="Read a research question",
)
def read_question(question_id: uuid.UUID, session: SessionDep) -> QuestionResponse:
    question = get_question(session, question_id)
    if question is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research question not found",
        )
    return QuestionResponse.model_validate(question)
