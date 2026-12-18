import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from app.api.dependencies import SessionDep
from app.api.schemas.events import EventListResponse, EventResponse
from app.api.schemas.runs import RunListResponse, RunResponse
from app.application.registry import get_question
from app.application.runs import get_run, list_events_for_run, list_runs
from app.domain.runs import RunStatus


router = APIRouter(prefix="/api/v1", tags=["runs"])

LimitQuery = Annotated[int | None, Query(ge=1, le=100)]
OffsetQuery = Annotated[int, Query(ge=0)]


@router.get(
    "/runs",
    response_model=RunListResponse,
    summary="List research runs",
    description=(
        "Read registered research runs. Status is the workflow state of a run. "
        "It is not a judgement of the research question. "
        "Optional question_id, status, limit, and offset. "
        "Results are ordered by created_at, then id."
    ),
)
def read_runs(
    session: SessionDep,
    question_id: uuid.UUID | None = None,
    run_status: RunStatus | None = Query(default=None, alias="status"),
    limit: LimitQuery = None,
    offset: OffsetQuery = 0,
) -> RunListResponse:
    runs = list_runs(
        session,
        question_id=question_id,
        status=run_status,
        limit=limit,
        offset=offset,
    )
    return RunListResponse(items=[RunResponse.model_validate(run) for run in runs])


@router.get("/runs/{run_id}", response_model=RunResponse, summary="Read a research run")
def read_run(run_id: uuid.UUID, session: SessionDep) -> RunResponse:
    run = get_run(session, run_id)
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Research run not found")
    return RunResponse.model_validate(run)


@router.get(
    "/questions/{question_id}/runs",
    response_model=RunListResponse,
    summary="List research runs for a question",
)
def read_question_runs(
    question_id: uuid.UUID,
    session: SessionDep,
    run_status: RunStatus | None = Query(default=None, alias="status"),
    limit: LimitQuery = None,
    offset: OffsetQuery = 0,
) -> RunListResponse:
    if get_question(session, question_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research question not found",
        )
    runs = list_runs(
        session,
        question_id=question_id,
        status=run_status,
        limit=limit,
        offset=offset,
    )
    return RunListResponse(items=[RunResponse.model_validate(run) for run in runs])


@router.get(
    "/runs/{run_id}/events",
    response_model=EventListResponse,
    summary="List events for a research run",
    description="Events whose subject is this run. Ordered by recorded_at descending, then id.",
)
def read_run_events(
    run_id: uuid.UUID,
    session: SessionDep,
    limit: LimitQuery = None,
    offset: OffsetQuery = 0,
) -> EventListResponse:
    events = list_events_for_run(session, run_id, limit=limit, offset=offset)
    if events is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Research run not found")
    return EventListResponse(items=[EventResponse.model_validate(event) for event in events])
