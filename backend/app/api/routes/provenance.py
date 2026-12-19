import uuid

from fastapi import APIRouter, HTTPException, status

from app.api.dependencies import SessionDep
from app.api.schemas.provenance import ProvenanceResponse
from app.application.provenance import build_provenance


router = APIRouter(prefix="/api/v1", tags=["provenance"])


@router.get(
    "/runs/{run_id}/provenance",
    response_model=ProvenanceResponse,
    summary="Read the provenance of one research run",
    description=(
        "Assemble a read-only provenance report from stored run records. "
        "The report does not change the run, and it does not treat the chain as proof."
    ),
)
def read_run_provenance(run_id: uuid.UUID, session: SessionDep) -> ProvenanceResponse:
    report = build_provenance(session, run_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Research run not found")
    return ProvenanceResponse.model_validate(report)
