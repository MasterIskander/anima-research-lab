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
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.domain.registry import ProgrammeStatus, ProjectStatus
from app.infrastructure.base import Base


def _enum_values(enum_type: type[ProgrammeStatus] | type[ProjectStatus]) -> list[str]:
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
