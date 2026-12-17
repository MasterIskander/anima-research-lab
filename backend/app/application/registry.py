import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.domain.registry import HypothesisStatus, QuestionStatus
from app.infrastructure.models import (
    ResearchHypothesis,
    ResearchProgramme,
    ResearchProject,
    ResearchQuestion,
)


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


def list_questions(
    session: Session,
    *,
    project_id: uuid.UUID | None = None,
    status: QuestionStatus | None = None,
) -> Sequence[ResearchQuestion]:
    statement = select(ResearchQuestion)
    if project_id is not None:
        statement = statement.where(ResearchQuestion.project_id == project_id)
    if status is not None:
        statement = statement.where(ResearchQuestion.status == status)
    statement = statement.order_by(ResearchQuestion.created_at, ResearchQuestion.slug)
    return session.scalars(statement).all()


def get_question(session: Session, question_id: uuid.UUID) -> ResearchQuestion | None:
    return session.get(ResearchQuestion, question_id)


def list_hypotheses(
    session: Session,
    *,
    question_id: uuid.UUID | None = None,
    status: HypothesisStatus | None = None,
) -> Sequence[ResearchHypothesis]:
    statement = select(ResearchHypothesis).options(joinedload(ResearchHypothesis.question))
    if question_id is not None:
        statement = statement.where(ResearchHypothesis.question_id == question_id)
    if status is not None:
        statement = statement.where(ResearchHypothesis.status == status)
    statement = statement.order_by(ResearchHypothesis.created_at, ResearchHypothesis.slug)
    return session.scalars(statement).unique().all()


def get_hypothesis(session: Session, hypothesis_id: uuid.UUID) -> ResearchHypothesis | None:
    statement = (
        select(ResearchHypothesis)
        .options(joinedload(ResearchHypothesis.question))
        .where(ResearchHypothesis.id == hypothesis_id)
    )
    return session.scalars(statement).unique().one_or_none()
