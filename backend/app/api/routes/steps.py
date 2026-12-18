import uuid

from fastapi import APIRouter, HTTPException, status

from app.api.dependencies import SessionDep
from app.api.schemas.steps import RunStepListResponse, RunStepResponse
from app.application.runtime import get_run_step, list_run_steps


router = APIRouter(prefix="/api/v1", tags=["runtime"])


@router.get(
    "/runs/{run_id}/steps",
    response_model=RunStepListResponse,
    summary="List execution steps for a research run",
)
def read_run_steps(run_id: uuid.UUID, session: SessionDep) -> RunStepListResponse:
    steps = list_run_steps(session, run_id)
    if steps is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Research run not found")
    return RunStepListResponse(items=[RunStepResponse.model_validate(step) for step in steps])


@router.get("/steps/{step_id}", response_model=RunStepResponse, summary="Read one execution step")
def read_step(step_id: uuid.UUID, session: SessionDep) -> RunStepResponse:
    step = get_run_step(session, step_id)
    if step is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Research run step not found")
    return RunStepResponse.model_validate(step)
