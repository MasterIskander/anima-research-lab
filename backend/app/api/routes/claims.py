import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from app.api.dependencies import SessionDep
from app.api.schemas.claims import (
    ClaimEvidenceListResponse,
    ClaimEvidenceItem,
    ClaimListResponse,
    ClaimResponse,
    EvidenceClaimItem,
    EvidenceClaimListResponse,
    EvidenceListResponse,
    EvidenceResponse,
)
from app.application.claims import (
    get_claim,
    get_evidence,
    list_claims,
    list_claims_for_evidence,
    list_evidence,
    list_evidence_for_claim,
)
from app.application.registry import get_question
from app.domain.registry import ClaimEvidenceRelation, ClaimStatus, EvidenceType


claims_router = APIRouter(prefix="/api/v1", tags=["claims"])
evidence_router = APIRouter(prefix="/api/v1", tags=["evidence"])

LimitQuery = Annotated[int | None, Query(ge=1, le=100)]
OffsetQuery = Annotated[int, Query(ge=0)]


@claims_router.get(
    "/claims",
    response_model=ClaimListResponse,
    summary="List research claims",
    description=(
        "Optional filters: question_id, hypothesis_id, and status. "
        "Status is a recorded assessment, not a value computed from evidence links. "
        "Optional limit and offset narrow the list."
    ),
)
def read_claims(
    session: SessionDep,
    question_id: uuid.UUID | None = None,
    hypothesis_id: uuid.UUID | None = None,
    claim_status: ClaimStatus | None = Query(default=None, alias="status"),
    limit: LimitQuery = None,
    offset: OffsetQuery = 0,
) -> ClaimListResponse:
    claims = list_claims(
        session,
        question_id=question_id,
        hypothesis_id=hypothesis_id,
        status=claim_status,
        limit=limit,
        offset=offset,
    )
    return ClaimListResponse(items=[ClaimResponse.model_validate(claim) for claim in claims])


@claims_router.get("/claims/{claim_id}", response_model=ClaimResponse, summary="Read a claim")
def read_claim(claim_id: uuid.UUID, session: SessionDep) -> ClaimResponse:
    claim = get_claim(session, claim_id)
    if claim is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Research claim not found")
    return ClaimResponse.model_validate(claim)


@claims_router.get(
    "/questions/{question_id}/claims",
    response_model=ClaimListResponse,
    summary="List claims for a research question",
)
def read_question_claims(
    question_id: uuid.UUID,
    session: SessionDep,
    claim_status: ClaimStatus | None = Query(default=None, alias="status"),
    limit: LimitQuery = None,
    offset: OffsetQuery = 0,
) -> ClaimListResponse:
    if get_question(session, question_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Research question not found",
        )
    claims = list_claims(
        session,
        question_id=question_id,
        status=claim_status,
        limit=limit,
        offset=offset,
    )
    return ClaimListResponse(items=[ClaimResponse.model_validate(claim) for claim in claims])


@claims_router.get(
    "/claims/{claim_id}/evidence",
    response_model=ClaimEvidenceListResponse,
    summary="List evidence linked to a claim",
)
def read_claim_evidence(
    claim_id: uuid.UUID,
    session: SessionDep,
    relation: ClaimEvidenceRelation | None = None,
    limit: LimitQuery = None,
    offset: OffsetQuery = 0,
) -> ClaimEvidenceListResponse:
    if get_claim(session, claim_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Research claim not found")
    links = list_evidence_for_claim(
        session,
        claim_id,
        relation=relation,
        limit=limit,
        offset=offset,
    )
    return ClaimEvidenceListResponse(
        items=[ClaimEvidenceItem.model_validate(link) for link in links]
    )


@evidence_router.get(
    "/evidence",
    response_model=EvidenceListResponse,
    summary="List evidence",
    description="Optional filters: evidence_type, limit, and offset. Registration does not certify reliability.",
)
def read_evidence_collection(
    session: SessionDep,
    evidence_type: EvidenceType | None = None,
    limit: LimitQuery = None,
    offset: OffsetQuery = 0,
) -> EvidenceListResponse:
    records = list_evidence(
        session,
        evidence_type=evidence_type,
        limit=limit,
        offset=offset,
    )
    return EvidenceListResponse(
        items=[EvidenceResponse.model_validate(record) for record in records]
    )


@evidence_router.get(
    "/evidence/{evidence_id}",
    response_model=EvidenceResponse,
    summary="Read one evidence record",
)
def read_evidence(evidence_id: uuid.UUID, session: SessionDep) -> EvidenceResponse:
    record = get_evidence(session, evidence_id)
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence not found")
    return EvidenceResponse.model_validate(record)


@evidence_router.get(
    "/evidence/{evidence_id}/claims",
    response_model=EvidenceClaimListResponse,
    summary="List claims linked to evidence",
)
def read_evidence_claims(
    evidence_id: uuid.UUID,
    session: SessionDep,
    relation: ClaimEvidenceRelation | None = None,
    limit: LimitQuery = None,
    offset: OffsetQuery = 0,
) -> EvidenceClaimListResponse:
    if get_evidence(session, evidence_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence not found")
    links = list_claims_for_evidence(
        session,
        evidence_id,
        relation=relation,
        limit=limit,
        offset=offset,
    )
    return EvidenceClaimListResponse(
        items=[EvidenceClaimItem.model_validate(link) for link in links]
    )
