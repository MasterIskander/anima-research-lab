import uuid
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.events import ActorType, EventDraft, EventRecordError, validate_event_input
from app.infrastructure.models import ResearchEvent, ResearchRun


def record_event(session: Session, draft: EventDraft) -> ResearchEvent:
    """Append one validated event. This service has no update or delete path."""

    validated = validate_event_input(draft)
    _lock_run_subject(session, validated.subject_type, validated.subject_id)
    if validated.event_id is not None:
        existing = session.get(ResearchEvent, validated.event_id)
        if existing is not None:
            raise EventRecordError("An event with this id already exists")
    if (
        validated.causation_id is not None
        and session.get(ResearchEvent, validated.causation_id) is None
    ):
        raise EventRecordError("The causation reference does not exist")

    event = ResearchEvent(
        id=validated.event_id or uuid.uuid4(),
        event_type=validated.event_type,
        schema_version=validated.schema_version,
        occurred_at=validated.occurred_at,
        actor_type=validated.actor_type,
        actor_id=validated.actor_id,
        subject_type=validated.subject_type,
        subject_id=validated.subject_id,
        correlation_id=validated.correlation_id,
        causation_id=validated.causation_id,
        payload=validated.payload,
    )
    session.add(event)
    session.flush()
    session.refresh(event)
    return event


def _lock_run_subject(session: Session, subject_type: str, subject_id: uuid.UUID | None) -> None:
    """Serialize ledger writes for one research run before recorded_at is assigned."""

    if subject_type != "research_run" or subject_id is None:
        return
    session.flush()
    session.scalar(select(ResearchRun.id).where(ResearchRun.id == subject_id).with_for_update())


def _apply_event_filters(
    statement,
    *,
    event_type: str | None = None,
    actor_type: ActorType | None = None,
    actor_id: str | None = None,
    subject_type: str | None = None,
    subject_id: uuid.UUID | None = None,
    correlation_id: uuid.UUID | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
):
    if event_type is not None:
        statement = statement.where(ResearchEvent.event_type == event_type)
    if actor_type is not None:
        statement = statement.where(ResearchEvent.actor_type == actor_type)
    if actor_id is not None:
        statement = statement.where(ResearchEvent.actor_id == actor_id)
    if subject_type is not None:
        statement = statement.where(ResearchEvent.subject_type == subject_type)
    if subject_id is not None:
        statement = statement.where(ResearchEvent.subject_id == subject_id)
    if correlation_id is not None:
        statement = statement.where(ResearchEvent.correlation_id == correlation_id)
    if since is not None:
        statement = statement.where(ResearchEvent.occurred_at >= since)
    if until is not None:
        statement = statement.where(ResearchEvent.occurred_at <= until)
    return statement


def list_events(
    session: Session,
    *,
    event_type: str | None = None,
    actor_type: ActorType | None = None,
    actor_id: str | None = None,
    subject_type: str | None = None,
    subject_id: uuid.UUID | None = None,
    correlation_id: uuid.UUID | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> Sequence[ResearchEvent]:
    statement = _apply_event_filters(
        select(ResearchEvent),
        event_type=event_type,
        actor_type=actor_type,
        actor_id=actor_id,
        subject_type=subject_type,
        subject_id=subject_id,
        correlation_id=correlation_id,
        since=since,
        until=until,
    )
    statement = statement.order_by(ResearchEvent.recorded_at.desc(), ResearchEvent.id.asc())
    statement = statement.offset(offset)
    if limit is not None:
        statement = statement.limit(limit)
    return session.scalars(statement).all()


def count_events(
    session: Session,
    *,
    event_type: str | None = None,
    actor_type: ActorType | None = None,
    actor_id: str | None = None,
    subject_type: str | None = None,
    subject_id: uuid.UUID | None = None,
    correlation_id: uuid.UUID | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
) -> int:
    statement = _apply_event_filters(
        select(func.count()).select_from(ResearchEvent),
        event_type=event_type,
        actor_type=actor_type,
        actor_id=actor_id,
        subject_type=subject_type,
        subject_id=subject_id,
        correlation_id=correlation_id,
        since=since,
        until=until,
    )
    return int(session.scalar(statement) or 0)


def get_event(session: Session, event_id: uuid.UUID) -> ResearchEvent | None:
    return session.get(ResearchEvent, event_id)


def list_caused_events(
    session: Session,
    event_id: uuid.UUID,
    *,
    limit: int | None = None,
    offset: int = 0,
) -> Sequence[ResearchEvent]:
    statement = (
        select(ResearchEvent)
        .where(ResearchEvent.causation_id == event_id)
        .order_by(ResearchEvent.recorded_at.desc(), ResearchEvent.id.asc())
        .offset(offset)
    )
    if limit is not None:
        statement = statement.limit(limit)
    return session.scalars(statement).all()
