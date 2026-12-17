import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.domain.registry import ClaimEvidenceRelation, ClaimStatus, EvidenceType
from app.infrastructure.models import ResearchClaim, ResearchClaimEvidence, ResearchEvidence


def _page(statement, *, limit: int | None, offset: int):
    statement = statement.offset(offset)
    if limit is not None:
        statement = statement.limit(limit)
    return statement


def list_claims(
    session: Session,
    *,
    question_id: uuid.UUID | None = None,
    hypothesis_id: uuid.UUID | None = None,
    status: ClaimStatus | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> Sequence[ResearchClaim]:
    statement = select(ResearchClaim).options(
        joinedload(ResearchClaim.question),
        joinedload(ResearchClaim.hypothesis),
    )
    if question_id is not None:
        statement = statement.where(ResearchClaim.question_id == question_id)
    if hypothesis_id is not None:
        statement = statement.where(ResearchClaim.hypothesis_id == hypothesis_id)
    if status is not None:
        statement = statement.where(ResearchClaim.status == status)
    statement = statement.order_by(ResearchClaim.created_at, ResearchClaim.slug)
    statement = _page(statement, limit=limit, offset=offset)
    return session.scalars(statement).unique().all()


def get_claim(session: Session, claim_id: uuid.UUID) -> ResearchClaim | None:
    statement = (
        select(ResearchClaim)
        .options(
            joinedload(ResearchClaim.question),
            joinedload(ResearchClaim.hypothesis),
        )
        .where(ResearchClaim.id == claim_id)
    )
    return session.scalars(statement).unique().one_or_none()


def list_evidence(
    session: Session,
    *,
    evidence_type: EvidenceType | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> Sequence[ResearchEvidence]:
    statement = select(ResearchEvidence)
    if evidence_type is not None:
        statement = statement.where(ResearchEvidence.evidence_type == evidence_type)
    statement = statement.order_by(ResearchEvidence.created_at, ResearchEvidence.slug)
    statement = _page(statement, limit=limit, offset=offset)
    return session.scalars(statement).all()


def get_evidence(session: Session, evidence_id: uuid.UUID) -> ResearchEvidence | None:
    return session.get(ResearchEvidence, evidence_id)


def list_evidence_for_claim(
    session: Session,
    claim_id: uuid.UUID,
    *,
    relation: ClaimEvidenceRelation | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> Sequence[ResearchClaimEvidence]:
    statement = (
        select(ResearchClaimEvidence)
        .options(joinedload(ResearchClaimEvidence.evidence))
        .where(ResearchClaimEvidence.claim_id == claim_id)
    )
    if relation is not None:
        statement = statement.where(ResearchClaimEvidence.relation == relation)
    statement = statement.order_by(ResearchClaimEvidence.created_at)
    statement = _page(statement, limit=limit, offset=offset)
    return session.scalars(statement).unique().all()


def list_claims_for_evidence(
    session: Session,
    evidence_id: uuid.UUID,
    *,
    relation: ClaimEvidenceRelation | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> Sequence[ResearchClaimEvidence]:
    statement = (
        select(ResearchClaimEvidence)
        .options(
            joinedload(ResearchClaimEvidence.claim).joinedload(ResearchClaim.question),
            joinedload(ResearchClaimEvidence.claim).joinedload(ResearchClaim.hypothesis),
        )
        .where(ResearchClaimEvidence.evidence_id == evidence_id)
    )
    if relation is not None:
        statement = statement.where(ResearchClaimEvidence.relation == relation)
    statement = statement.order_by(ResearchClaimEvidence.created_at)
    statement = _page(statement, limit=limit, offset=offset)
    return session.scalars(statement).unique().all()
