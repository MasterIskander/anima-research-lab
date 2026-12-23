import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.domain.agents import AgentOrigin, AgentStatus, AgentType, RoleStatus
from app.domain.model_profiles import ProfileStatus
from app.domain.events import ActorType
from app.domain.runs import RunStatus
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
    runs: Mapped[list["ResearchRun"]] = relationship(back_populates="question")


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


class ResearchEvent(Base):
    __tablename__ = "research_events"
    __table_args__ = (
        CheckConstraint(
            "schema_version > 0",
            name="ck_research_events_schema_version_positive",
        ),
        CheckConstraint("length(event_type) > 0", name="ck_research_events_event_type_not_empty"),
        CheckConstraint(
            "length(subject_type) > 0",
            name="ck_research_events_subject_type_not_empty",
        ),
        CheckConstraint(
            "actor_id IS NULL OR length(actor_id) > 0",
            name="ck_research_events_actor_id_not_empty",
        ),
        CheckConstraint(
            "jsonb_typeof(payload) = 'object'",
            name="ck_research_events_payload_object",
        ),
        CheckConstraint(
            "causation_id IS DISTINCT FROM id",
            name="ck_research_events_causation_not_self",
        ),
        Index("ix_research_events_event_type", "event_type"),
        Index("ix_research_events_occurred_at", "occurred_at"),
        Index("ix_research_events_recorded_at", "recorded_at"),
        Index("ix_research_events_actor", "actor_type", "actor_id"),
        Index("ix_research_events_subject", "subject_type", "subject_id"),
        Index("ix_research_events_correlation_id", "correlation_id"),
        Index("ix_research_events_causation_id", "causation_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_type: Mapped[str] = mapped_column(String(120), nullable=False)
    schema_version: Mapped[int] = mapped_column(Integer, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=text("clock_timestamp()"),
        nullable=False,
    )
    actor_type: Mapped[ActorType] = mapped_column(
        Enum(
            ActorType,
            name="event_actor_type",
            native_enum=True,
            values_callable=_enum_values,
        ),
        nullable=False,
    )
    actor_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    subject_type: Mapped[str] = mapped_column(String(80), nullable=False)
    subject_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    correlation_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    causation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "research_events.id",
            name="fk_research_events_causation_id",
            ondelete="RESTRICT",
        ),
        nullable=True,
    )
    payload: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text("'{}'::jsonb"),
    )


class ResearchRun(Base):
    __tablename__ = "research_runs"
    __table_args__ = (
        CheckConstraint("length(title) > 0", name="ck_research_runs_title_not_empty"),
        CheckConstraint("length(objective) > 0", name="ck_research_runs_objective_not_empty"),
        CheckConstraint(
            "created_by_id IS NULL OR length(created_by_id) > 0",
            name="ck_research_runs_created_by_id_not_empty",
        ),
        CheckConstraint(
            "failure_reason IS NULL OR length(failure_reason) > 0",
            name="ck_research_runs_failure_reason_not_empty",
        ),
        CheckConstraint(
            "proposed_plan IS NULL OR jsonb_typeof(proposed_plan) = 'object'",
            name="ck_research_runs_proposed_plan_object",
        ),
        CheckConstraint(
            "approved_plan IS NULL OR jsonb_typeof(approved_plan) = 'object'",
            name="ck_research_runs_approved_plan_object",
        ),
        CheckConstraint(
            "result_summary IS NULL OR jsonb_typeof(result_summary) = 'object'",
            name="ck_research_runs_result_summary_object",
        ),
        CheckConstraint(
            "execution_metadata IS NULL OR jsonb_typeof(execution_metadata) = 'object'",
            name="ck_research_runs_execution_metadata_object",
        ),
        Index("ix_research_runs_question_id", "question_id"),
        Index("ix_research_runs_status", "status"),
        Index("ix_research_runs_created_at", "created_at"),
        Index("ix_research_runs_correlation_id", "correlation_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    question_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "research_questions.id",
            name="fk_research_runs_question_id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    objective: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[RunStatus] = mapped_column(
        Enum(
            RunStatus,
            name="research_run_status",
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
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by_type: Mapped[ActorType] = mapped_column(
        Enum(
            ActorType,
            name="event_actor_type",
            native_enum=True,
            values_callable=_enum_values,
            create_type=False,
        ),
        nullable=False,
    )
    created_by_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    correlation_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    proposed_plan: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    approved_plan: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    result_summary: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    execution_metadata: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    question: Mapped[ResearchQuestion] = relationship(back_populates="runs")
    steps: Mapped[list["ResearchRunStep"]] = relationship(back_populates="run")


class Agent(Base):
    __tablename__ = "agents"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_agents_slug"),
        CheckConstraint("length(slug) > 0", name="ck_agents_slug_not_empty"),
        CheckConstraint("length(display_name) > 0", name="ck_agents_display_name_not_empty"),
        Index("ix_agents_agent_type", "agent_type"),
        Index("ix_agents_status", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(120), nullable=False)
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    agent_type: Mapped[AgentType] = mapped_column(
        Enum(AgentType, name="agent_type", native_enum=True, values_callable=_enum_values),
        nullable=False,
    )
    origin: Mapped[AgentOrigin] = mapped_column(
        Enum(AgentOrigin, name="agent_origin", native_enum=True, values_callable=_enum_values),
        nullable=False,
        default=AgentOrigin.LABORATORY,
        server_default="laboratory",
    )
    status: Mapped[AgentStatus] = mapped_column(
        Enum(AgentStatus, name="agent_status", native_enum=True, values_callable=_enum_values),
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

    assignments: Mapped[list["AgentRoleAssignment"]] = relationship(
        back_populates="agent",
        order_by="AgentRoleAssignment.assigned_at, AgentRoleAssignment.id",
    )
    model_profiles: Mapped[list["AgentModelProfile"]] = relationship(back_populates="agent")


class AgentRole(Base):
    __tablename__ = "agent_roles"
    __table_args__ = (
        UniqueConstraint("role_key", "version", name="uq_agent_roles_key_version"),
        CheckConstraint("length(role_key) > 0", name="ck_agent_roles_key_not_empty"),
        CheckConstraint("version > 0", name="ck_agent_roles_version_positive"),
        CheckConstraint("length(title) > 0", name="ck_agent_roles_title_not_empty"),
        CheckConstraint("length(description) > 0", name="ck_agent_roles_description_not_empty"),
        CheckConstraint(
            "anima_jsonb_string_array(responsibilities)",
            name="ck_agent_roles_responsibilities_strings",
        ),
        CheckConstraint(
            "anima_jsonb_string_array(constraints)",
            name="ck_agent_roles_constraints_strings",
        ),
        Index("ix_agent_roles_role_key", "role_key"),
        Index("ix_agent_roles_status", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    role_key: Mapped[str] = mapped_column(String(80), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    responsibilities: Mapped[list] = mapped_column(JSONB, nullable=False)
    constraints: Mapped[list] = mapped_column(JSONB, nullable=False)
    status: Mapped[RoleStatus] = mapped_column(
        Enum(
            RoleStatus,
            name="agent_role_status",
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

    assignments: Mapped[list["AgentRoleAssignment"]] = relationship(
        back_populates="role",
        order_by="AgentRoleAssignment.assigned_at, AgentRoleAssignment.id",
    )


class AgentRoleAssignment(Base):
    __tablename__ = "agent_role_assignments"
    __table_args__ = (
        CheckConstraint(
            "assigned_by_id IS NULL OR length(assigned_by_id) > 0",
            name="ck_agent_role_assignments_actor_id_not_empty",
        ),
        CheckConstraint(
            "revoked_at IS NULL OR revoked_at >= assigned_at",
            name="ck_agent_role_assignments_revoked_after_assigned",
        ),
        Index("ix_agent_role_assignments_agent_id", "agent_id"),
        Index("ix_agent_role_assignments_role_id", "role_id"),
        Index(
            "uq_agent_role_assignments_active",
            "agent_id",
            "role_id",
            unique=True,
            postgresql_where=text("revoked_at IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    agent_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("agents.id", name="fk_agent_role_assignments_agent_id", ondelete="RESTRICT"),
        nullable=False,
    )
    role_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "agent_roles.id",
            name="fk_agent_role_assignments_role_id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    assigned_by_type: Mapped[ActorType] = mapped_column(
        Enum(
            ActorType,
            name="event_actor_type",
            native_enum=True,
            values_callable=_enum_values,
            create_type=False,
        ),
        nullable=False,
    )
    assigned_by_id: Mapped[str | None] = mapped_column(String(200), nullable=True)

    agent: Mapped[Agent] = relationship(back_populates="assignments")
    role: Mapped[AgentRole] = relationship(back_populates="assignments")


class AgentModelProfile(Base):
    __tablename__ = "agent_model_profiles"
    __table_args__ = (
        UniqueConstraint(
            "agent_id",
            "profile_key",
            "version",
            name="uq_agent_model_profiles_agent_key_version",
        ),
        CheckConstraint("length(profile_key) > 0", name="ck_agent_model_profiles_key_not_empty"),
        CheckConstraint("version > 0", name="ck_agent_model_profiles_version_positive"),
        CheckConstraint(
            "length(provider_key) > 0",
            name="ck_agent_model_profiles_provider_not_empty",
        ),
        CheckConstraint("length(model_key) > 0", name="ck_agent_model_profiles_model_not_empty"),
        CheckConstraint(
            "length(display_name) > 0",
            name="ck_agent_model_profiles_display_name_not_empty",
        ),
        CheckConstraint(
            "jsonb_typeof(configuration) = 'object'",
            name="ck_agent_model_profiles_configuration_object",
        ),
        CheckConstraint(
            "anima_jsonb_keys_are_public(configuration)",
            name="ck_agent_model_profiles_configuration_public",
        ),
        CheckConstraint(
            "is_default = false OR status = 'active'::agent_model_profile_status",
            name="ck_agent_model_profiles_default_is_active",
        ),
        Index("ix_agent_model_profiles_agent_id", "agent_id"),
        Index("ix_agent_model_profiles_provider_key", "provider_key"),
        Index("ix_agent_model_profiles_status", "status"),
        Index("ix_agent_model_profiles_profile_key", "profile_key"),
        Index(
            "uq_agent_model_profiles_active_key",
            "agent_id",
            "profile_key",
            unique=True,
            postgresql_where=text("status = 'active'::agent_model_profile_status"),
        ),
        Index(
            "uq_agent_model_profiles_default",
            "agent_id",
            unique=True,
            postgresql_where=text(
                "is_default AND status = 'active'::agent_model_profile_status"
            ),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    agent_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("agents.id", name="fk_agent_model_profiles_agent_id", ondelete="RESTRICT"),
        nullable=False,
    )
    profile_key: Mapped[str] = mapped_column(String(80), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    provider_key: Mapped[str] = mapped_column(String(80), nullable=False)
    model_key: Mapped[str] = mapped_column(String(120), nullable=False)
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    configuration: Mapped[dict] = mapped_column(JSONB, nullable=False)
    status: Mapped[ProfileStatus] = mapped_column(
        Enum(
            ProfileStatus,
            name="agent_model_profile_status",
            native_enum=True,
            values_callable=_enum_values,
        ),
        nullable=False,
    )
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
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

    agent: Mapped[Agent] = relationship(back_populates="model_profiles")


class ResearchRunStep(Base):
    __tablename__ = "research_run_steps"
    __table_args__ = (
        UniqueConstraint("run_id", "sequence", name="uq_research_run_steps_run_sequence"),
        CheckConstraint("sequence > 0", name="ck_research_run_steps_sequence_positive"),
        CheckConstraint("role_version > 0", name="ck_research_run_steps_role_version_positive"),
        CheckConstraint(
            "model_profile_version > 0",
            name="ck_research_run_steps_profile_version_positive",
        ),
        CheckConstraint(
            "phase IN ('exploration', 'analysis', 'critique', 'synthesis')",
            name="ck_research_run_steps_phase",
        ),
        CheckConstraint(
            "status IN ('pending', 'running', 'succeeded', 'failed')",
            name="ck_research_run_steps_status",
        ),
        CheckConstraint(
            "jsonb_typeof(input_payload) = 'object'",
            name="ck_research_run_steps_input_object",
        ),
        CheckConstraint(
            "output_payload IS NULL OR jsonb_typeof(output_payload) = 'object'",
            name="ck_research_run_steps_output_object",
        ),
        CheckConstraint(
            "jsonb_typeof(execution_metadata) = 'object'",
            name="ck_research_run_steps_metadata_object",
        ),
        CheckConstraint(
            "error_code IS NULL OR length(error_code) > 0",
            name="ck_research_run_steps_error_code_not_empty",
        ),
        CheckConstraint(
            "output_schema_version IS NULL OR output_schema_version > 0",
            name="ck_research_run_steps_output_schema_positive",
        ),
        Index("ix_research_run_steps_run_id", "run_id"),
        Index("ix_research_run_steps_agent_id", "agent_id"),
        Index("ix_research_run_steps_status", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("research_runs.id", name="fk_research_run_steps_run_id", ondelete="RESTRICT"),
        nullable=False,
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    phase: Mapped[str] = mapped_column(String(40), nullable=False)
    role_key: Mapped[str] = mapped_column(String(80), nullable=False)
    agent_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("agents.id", name="fk_research_run_steps_agent_id", ondelete="RESTRICT"),
        nullable=False,
    )
    role_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("agent_roles.id", name="fk_research_run_steps_role_id", ondelete="RESTRICT"),
        nullable=False,
    )
    role_version: Mapped[int] = mapped_column(Integer, nullable=False)
    model_profile_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey(
            "agent_model_profiles.id",
            name="fk_research_run_steps_model_profile_id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    model_profile_version: Mapped[int] = mapped_column(Integer, nullable=False)
    provider_key: Mapped[str] = mapped_column(String(80), nullable=False)
    model_key: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    input_payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    output_payload: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    output_schema_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    execution_metadata: Mapped[dict] = mapped_column(JSONB, nullable=False)
    error_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    run: Mapped[ResearchRun] = relationship(back_populates="steps")
    agent: Mapped[Agent] = relationship()
    role: Mapped[AgentRole] = relationship()
    model_profile: Mapped[AgentModelProfile] = relationship()
