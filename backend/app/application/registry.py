import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infrastructure.models import ResearchProgramme, ResearchProject


def list_programmes(session: Session) -> Sequence[ResearchProgramme]:
    statement = select(ResearchProgramme).order_by(
        ResearchProgramme.created_at,
        ResearchProgramme.slug,
    )
    return session.scalars(statement).all()


def get_programme(session: Session, programme_id: uuid.UUID) -> ResearchProgramme | None:
    return session.get(ResearchProgramme, programme_id)


def list_projects(session: Session) -> Sequence[ResearchProject]:
    statement = select(ResearchProject).order_by(
        ResearchProject.created_at,
        ResearchProject.slug,
    )
    return session.scalars(statement).all()


def get_project(session: Session, project_id: uuid.UUID) -> ResearchProject | None:
    return session.get(ResearchProject, project_id)
