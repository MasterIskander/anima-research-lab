import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    text,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.domain.registry import (
    ClaimEvidenceRelation,
    ClaimStatus,
    EvidenceType,
    HypothesisStatus,
    ProgrammeStatus,
    ProjectStatus,
    QuestionPriority,
    QuestionStatus,
)
from app.infrastructure.base import Base


def _enum_values(enum_type: type) -> list[str]:
    return [member.value for member in enum_type]


class ResearchProgramme(Base):
    __tablename__ = "research_programmes"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_research_programmes_slug"),
        CheckConstraint("length(slug) > 0", name="ck_research_programmes_slug_not_empty"),
        CheckConstraint("length(title) > 0", name="ck_research_programmes_title_not_empty"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(120), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[ProgrammeStatus] = mapped_column(
        Enum(
            ProgrammeStatus,
            name="programme_status",
            native_enum=True,
            values_callable=_enum_values,
        ),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    projects: Mapped[list["ResearchProject"]] = relationship(
        back_populates="programme",
    )


class ResearchProject(Base):
    __tablename__ = "research_projects"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_research_projects_slug"),
        CheckConstraint("length(slug) > 0", name="ck_research_projects_slug_not_empty"),
        CheckConstraint("length(title) > 0", name="ck_research_projects_title_not_empty"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    programme_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "research_programmes.id",
            name="fk_research_projects_programme_id",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )
    slug: Mapped[str] = mapped_column(String(120), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[ProjectStatus] = mapped_column(
        Enum(
            ProjectStatus,
            name="project_status",
            native_enum=True,
            values_callable=_enum_values,
        ),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    programme: Mapped[ResearchProgramme] = relationship(back_populates="projects")
    questions: Mapped[list["ResearchQuestion"]] = relationship(back_populates="project")


class ResearchQuestion(Base):
    __tablename__ = "research_questions"
    __table_args__ = (
        UniqueConstraint(
            "project_id",
            "slug",
            name="uq_research_questions_project_slug",
        ),
        CheckConstraint("length(slug) > 0", name="ck_research_questions_slug_not_empty"),
        CheckConstraint("length(title) > 0", name="ck_research_questions_title_not_empty"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "research_projects.id",
            name="fk_research_questions_project_id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    slug: Mapped[str] = mapped_column(String(120), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[QuestionStatus] = mapped_column(
        Enum(
            QuestionStatus,
            name="question_status",
            native_enum=True,
            values_callable=_enum_values,
        ),
        nullable=False,
        index=True,
    )
    priority: Mapped[QuestionPriority] = mapped_column(
        Enum(
            QuestionPriority,
            name="question_priority",
            native_enum=True,
            values_callable=_enum_values,
        ),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    project: Mapped[ResearchProject] = relationship(back_populates="questions")
    hypotheses: Mapped[list["ResearchHypothesis"]] = relationship(back_populates="question")
    claims: Mapped[list["ResearchClaim"]] = relationship(back_populates="question")


class ResearchHypothesis(Base):
    __tablename__ = "research_hypotheses"
    __table_args__ = (
        UniqueConstraint(
            "question_id",
            "slug",
            name="uq_research_hypotheses_question_slug",
        ),
        CheckConstraint("length(slug) > 0", name="ck_research_hypotheses_slug_not_empty"),
        CheckConstraint("length(title) > 0", name="ck_research_hypotheses_title_not_empty"),
        CheckConstraint("length(statement) > 0", name="ck_research_hypotheses_statement_not_empty"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    question_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "research_questions.id",
            name="fk_research_hypotheses_question_id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    slug: Mapped[str] = mapped_column(String(120), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    statement: Mapped[str] = mapped_column(Text, nullable=False)
    rationale: Mapped[str | None] = mapped_column(Text, nullable=True)
    scope: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[HypothesisStatus] = mapped_column(
        Enum(
            HypothesisStatus,
            name="hypothesis_status",
            native_enum=True,
            values_callable=_enum_values,
        ),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    question: Mapped[ResearchQuestion] = relationship(back_populates="hypotheses")
    claims: Mapped[list["ResearchClaim"]] = relationship(back_populates="hypothesis")


class ResearchClaim(Base):
    __tablename__ = "research_claims"
    __table_args__ = (
        UniqueConstraint("question_id", "slug", name="uq_research_claims_question_slug"),
        CheckConstraint("length(slug) > 0", name="ck_research_claims_slug_not_empty"),
        CheckConstraint("length(statement) > 0", name="ck_research_claims_statement_not_empty"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    question_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "research_questions.id",
            name="fk_research_claims_question_id",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )
    hypothesis_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "research_hypotheses.id",
            name="fk_research_claims_hypothesis_id",
            ondelete="RESTRICT",
        ),
        nullable=True,
        index=True,
    )
    slug: Mapped[str] = mapped_column(String(120), nullable=False)
    statement: Mapped[str] = mapped_column(Text, nullable=False)
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[ClaimStatus] = mapped_column(
        Enum(
            ClaimStatus,
            name="claim_status",
            native_enum=True,
            values_callable=_enum_values,
        ),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    question: Mapped[ResearchQuestion] = relationship(back_populates="claims")
    hypothesis: Mapped[ResearchHypothesis | None] = relationship(back_populates="claims")
    evidence_links: Mapped[list["ResearchClaimEvidence"]] = relationship(
        back_populates="claim",
    )


class ResearchEvidence(Base):
    __tablename__ = "research_evidence"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_research_evidence_slug"),
        CheckConstraint("length(slug) > 0", name="ck_research_evidence_slug_not_empty"),
        CheckConstraint("length(title) > 0", name="ck_research_evidence_title_not_empty"),
        CheckConstraint("length(description) > 0", name="ck_research_evidence_description_not_empty"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(120), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_type: Mapped[EvidenceType] = mapped_column(
        Enum(
            EvidenceType,
            name="evidence_type",
            native_enum=True,
            values_callable=_enum_values,
        ),
        nullable=False,
        index=True,
    )
    source_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_reference: Mapped[str | None] = mapped_column(Text, nullable=True)
    methodology: Mapped[str | None] = mapped_column(Text, nullable=True)
    provenance: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'{}'::jsonb"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    claim_links: Mapped[list["ResearchClaimEvidence"]] = relationship(
        back_populates="evidence",
    )


class ResearchClaimEvidence(Base):
    __tablename__ = "research_claim_evidence"
    __table_args__ = (
        UniqueConstraint(
            "claim_id",
            "evidence_id",
            "relation",
            name="uq_research_claim_evidence_relation",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    claim_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "research_claims.id",
            name="fk_research_claim_evidence_claim_id",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )
    evidence_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "research_evidence.id",
            name="fk_research_claim_evidence_evidence_id",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )
    relation: Mapped[ClaimEvidenceRelation] = mapped_column(
        Enum(
            ClaimEvidenceRelation,
            name="claim_evidence_relation",
            native_enum=True,
            values_callable=_enum_values,
        ),
        nullable=False,
    )
    rationale: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    claim: Mapped[ResearchClaim] = relationship(back_populates="evidence_links")
    evidence: Mapped[ResearchEvidence] = relationship(back_populates="claim_links")
