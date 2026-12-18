import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from app.api.dependencies import SessionDep
from app.api.schemas.events import EventCountResponse, EventListResponse, EventResponse
from app.application.events import count_events, get_event, list_caused_events, list_events
from app.domain.events import ActorType


router = APIRouter(prefix="/api/v1", tags=["events"])

LimitQuery = Annotated[int | None, Query(ge=1, le=100)]
OffsetQuery = Annotated[int, Query(ge=0)]


def _aware(value: datetime | None, name: str) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"{name} must include a timezone",
        )
    return value


def _bounds(since: datetime | None, until: datetime | None) -> tuple[datetime | None, datetime | None]:
    since = _aware(since, "since")
    until = _aware(until, "until")
    if since is not None and until is not None and until < since:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="until must not be earlier than since",
        )
    return since, until


@router.get(
    "/events",
    response_model=EventListResponse,
    summary="List research events",
    description=(
        "Read the append-only research event ledger. "
        "since and until filter occurred_at, the claimed event time, and are inclusive. "
        "Results are ordered by recorded_at descending, then id ascending. "
        "The ledger is not backfilled."
    ),
)
def read_events(
    session: SessionDep,
    event_type: Annotated[str | None, Query(min_length=1, max_length=120)] = None,
    actor_type: ActorType | None = None,
    actor_id: Annotated[str | None, Query(min_length=1, max_length=200)] = None,
    subject_type: Annotated[str | None, Query(min_length=1, max_length=80)] = None,
    subject_id: uuid.UUID | None = None,
    correlation_id: uuid.UUID | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
    limit: LimitQuery = None,
    offset: OffsetQuery = 0,
) -> EventListResponse:
    since, until = _bounds(since, until)
    events = list_events(
        session,
        event_type=event_type,
        actor_type=actor_type,
        actor_id=actor_id,
        subject_type=subject_type,
        subject_id=subject_id,
        correlation_id=correlation_id,
        since=since,
        until=until,
        limit=limit,
        offset=offset,
    )
    return EventListResponse(items=[EventResponse.model_validate(event) for event in events])


@router.get(
    "/events/count",
    response_model=EventCountResponse,
    summary="Count research events",
    description=(
        "Count ledger rows with SQL COUNT(*). "
        "The filters match GET /api/v1/events. "
        "since and until filter occurred_at and are inclusive. "
        "The count does not depend on list pagination."
    ),
)
def read_event_count(
    session: SessionDep,
    event_type: Annotated[str | None, Query(min_length=1, max_length=120)] = None,
    actor_type: ActorType | None = None,
    actor_id: Annotated[str | None, Query(min_length=1, max_length=200)] = None,
    subject_type: Annotated[str | None, Query(min_length=1, max_length=80)] = None,
    subject_id: uuid.UUID | None = None,
    correlation_id: uuid.UUID | None = None,
    since: datetime | None = None,
    until: datetime | None = None,
) -> EventCountResponse:
    since, until = _bounds(since, until)
    return EventCountResponse(
        count=count_events(
            session,
            event_type=event_type,
            actor_type=actor_type,
            actor_id=actor_id,
            subject_type=subject_type,
            subject_id=subject_id,
            correlation_id=correlation_id,
            since=since,
            until=until,
        )
    )


@router.get(
    "/events/{event_id}",
    response_model=EventResponse,
    summary="Read one research event",
)
def read_event(event_id: uuid.UUID, session: SessionDep) -> EventResponse:
    event = get_event(session, event_id)
    if event is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Research event not found")
    return EventResponse.model_validate(event)


@router.get(
    "/events/{event_id}/caused-events",
    response_model=EventListResponse,
    summary="List events caused by one event",
    description="Returns events whose causation_id is the requested event.",
)
def read_caused_events(
    event_id: uuid.UUID,
    session: SessionDep,
    limit: LimitQuery = None,
    offset: OffsetQuery = 0,
) -> EventListResponse:
    if get_event(session, event_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Research event not found")
    events = list_caused_events(session, event_id, limit=limit, offset=offset)
    return EventListResponse(items=[EventResponse.model_validate(event) for event in events])
