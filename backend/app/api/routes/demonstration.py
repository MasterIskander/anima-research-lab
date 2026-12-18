from fastapi import APIRouter, HTTPException, status

from app.api.dependencies import SessionDep
from app.api.schemas.demonstration import DemonstrationResponse
from app.demonstration.service import DemonstrationError, read_demonstration


router = APIRouter(prefix="/api/v1", tags=["demonstration"])


@router.get(
    "/demonstration",
    response_model=DemonstrationResponse,
    summary="Read the PROJECT SENTIENCE demonstration",
    description=(
        "Read the registered question and any demonstration run already stored. "
        "This route does not prepare, approve, execute, or review a run."
    ),
)
def read_project_sentience(session: SessionDep) -> DemonstrationResponse:
    try:
        payload = read_demonstration(session)
    except DemonstrationError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return DemonstrationResponse.model_validate(payload)
