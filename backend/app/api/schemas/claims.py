import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.api.schemas.registry import HypothesisQuestion
from app.domain.registry import ClaimEvidenceRelation, ClaimStatus, EvidenceType


class EvidenceProvenance(BaseModel):
    model_config = ConfigDict(extra="ignore")

    source_identity: str | None = None
    source_url: str | None = None
    source_reference: str | None = None
    collection_method: str | None = None
    collected_at: datetime | None = None
    responsible_actor: str | None = None
    version: str | None = None
    checksum: str | None = None


class ClaimResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    question_id: uuid.UUID
    hypothesis_id: uuid.UUID | None
    slug: str
    statement: str
    explanation: str | None
    status: ClaimStatus
    created_at: datetime
    updated_at: datetime
    question: HypothesisQuestion
    hypothesis: HypothesisQuestion | None = None


class ClaimListResponse(BaseModel):
    items: list[ClaimResponse]


class EvidenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    title: str
    description: str
    evidence_type: EvidenceType
    source_url: str | None
    source_reference: str | None
    methodology: str | None
    provenance: EvidenceProvenance = Field(default_factory=EvidenceProvenance)
    created_at: datetime
    updated_at: datetime


class EvidenceListResponse(BaseModel):
    items: list[EvidenceResponse]


class ClaimEvidenceItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    relation: ClaimEvidenceRelation
    rationale: str | None
    created_at: datetime
    evidence: EvidenceResponse


class ClaimEvidenceListResponse(BaseModel):
    items: list[ClaimEvidenceItem]


class EvidenceClaimItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    relation: ClaimEvidenceRelation
    rationale: str | None
    created_at: datetime
    claim: ClaimResponse


class EvidenceClaimListResponse(BaseModel):
    items: list[EvidenceClaimItem]
