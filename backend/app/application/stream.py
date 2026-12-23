"""Read-only SSE projection of the research event ledger.

The stream notifies. The ledger remains the source of truth. Each poll opens a
short session and closes it before waiting.
"""

from __future__ import annotations

import json
import re
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.api.schemas.stream import StreamEvent
from app.domain.runs import ReviewDecision, RunStatus, is_terminal
from app.infrastructure.models import ResearchEvent, ResearchRun


BATCH_SIZE = 100
_SAFE_TOKEN = re.compile(r"^[a-z][a-z0-9_]{0,79}$")
_SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:+/-]{0,199}$")
_PHASE = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
_PROVIDER = re.compile(r"^[a-z][a-z0-9_-]{0,79}$")
_MODEL = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")
_EVENT_TYPE = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*){2,}$")
_STEP_FAILURE_PREFIX = "Research step failed: "
_active_streams = 0

SessionFactory = Callable[[], Session]


class StreamCursorError(ValueError):
    """The requested stream cursor cannot be used for this run."""


@dataclass(frozen=True, slots=True)
class StreamCursor:
    recorded_at: datetime
    event_id: uuid.UUID


def active_stream_count() -> int:
    return _active_streams


def begin_stream() -> None:
    global _active_streams
    _active_streams += 1


def end_stream() -> None:
    global _active_streams
    if _active_streams > 0:
        _active_streams -= 1


def run_exists(session: Session, run_id: uuid.UUID) -> bool:
    return session.get(ResearchRun, run_id) is not None


def resolve_cursor(session: Session, run_id: uuid.UUID, event_id: uuid.UUID) -> StreamCursor:
    event = session.get(ResearchEvent, event_id)
    if event is None:
        raise StreamCursorError("The stream cursor was not found")
    if event.subject_type != "research_run" or event.subject_id != run_id:
        raise StreamCursorError("The stream cursor does not belong to this run")
    return StreamCursor(recorded_at=event.recorded_at, event_id=event.id)


def list_run_events_after(
    session: Session,
    run_id: uuid.UUID,
    cursor: StreamCursor | None,
    *,
    limit: int = BATCH_SIZE,
) -> list[ResearchEvent]:
    statement = select(ResearchEvent).where(
        ResearchEvent.subject_type == "research_run",
        ResearchEvent.subject_id == run_id,
    )
    if cursor is not None:
        statement = statement.where(
            or_(
                ResearchEvent.recorded_at > cursor.recorded_at,
                and_(
                    ResearchEvent.recorded_at == cursor.recorded_at,
                    ResearchEvent.id > cursor.event_id,
                ),
            )
        )
    statement = statement.order_by(ResearchEvent.recorded_at.asc(), ResearchEvent.id.asc()).limit(limit)
    return list(session.scalars(statement).all())


def run_status_is_terminal(session: Session, run_id: uuid.UUID) -> bool | None:
    run = session.get(ResearchRun, run_id)
    if run is None:
        return None
    return is_terminal(run.status)


def project_event(event: ResearchEvent) -> StreamEvent | None:
    if not isinstance(event.event_type, str) or not _EVENT_TYPE.fullmatch(event.event_type):
        return None
    payload = event.payload if isinstance(event.payload, dict) else {}
    projected = {
        "id": event.id,
        "event_type": event.event_type,
        "occurred_at": event.occurred_at,
        "recorded_at": event.recorded_at,
        "actor_type": event.actor_type,
    }
    actor_id = _safe_id(event.actor_id)
    if actor_id is not None:
        projected["actor_id"] = actor_id
    step_id = _uuid_field(payload.get("step_id"))
    if step_id is not None:
        projected["step_id"] = step_id
    sequence = _positive_int(payload.get("sequence"))
    if sequence is not None:
        projected["sequence"] = sequence
    phase = _match(payload.get("phase"), _PHASE)
    if phase is not None:
        projected["phase"] = phase
    provider_key = _match(payload.get("provider_key"), _PROVIDER)
    if provider_key is not None:
        projected["provider_key"] = provider_key
    model_key = _match(payload.get("model_key"), _MODEL)
    if model_key is not None:
        projected["model_key"] = model_key
    profile_version = _positive_int(payload.get("profile_version"))
    if profile_version is not None:
        projected["profile_version"] = profile_version
    step_count = _non_negative_int(payload.get("step_count"))
    if step_count is not None:
        projected["step_count"] = step_count
    reason = _safe_reason(payload.get("reason")) or _safe_reason(payload.get("failure_reason"))
    if reason is not None:
        projected["reason"] = reason
    from_status = _run_status(payload.get("from_status"))
    if from_status is not None:
        projected["from_status"] = from_status
    to_status = _run_status(payload.get("to_status"))
    if to_status is not None:
        projected["to_status"] = to_status
    review_decision = _review_decision(payload.get("review_decision"))
    if review_decision is not None:
        projected["review_decision"] = review_decision
    reviewer_id = _safe_id(payload.get("reviewer_id"))
    if reviewer_id is not None:
        projected["reviewer_id"] = reviewer_id
    return StreamEvent.model_validate(projected)


def encode_sse(event: StreamEvent) -> str:
    payload = event.model_dump(mode="json", exclude_none=True)
    return (
        f"id: {event.id}\n"
        f"event: research_event\n"
        f"data: {json.dumps(payload, separators=(',', ':'))}\n\n"
    )


def heartbeat_comment() -> str:
    return ": heartbeat\n\n"


def poll_run_events(
    factory: SessionFactory,
    run_id: uuid.UUID,
    cursor: StreamCursor | None,
) -> tuple[list[StreamEvent], StreamCursor | None, bool]:
    """Return the next batch, the advanced cursor, and whether the run is terminal.

    The session is closed before the caller waits.
    """

    session = factory()
    try:
        terminal = run_status_is_terminal(session, run_id)
        events = list_run_events_after(session, run_id, cursor)
        projected = [item for item in (project_event(event) for event in events) if item is not None]
        next_cursor = cursor
        if events:
            last = events[-1]
            next_cursor = StreamCursor(recorded_at=last.recorded_at, event_id=last.id)
        finished = terminal is True and len(events) < BATCH_SIZE
        if terminal is None:
            finished = True
        return projected, next_cursor, finished
    finally:
        session.close()


def _uuid_field(value: object) -> uuid.UUID | None:
    if isinstance(value, uuid.UUID):
        return value
    if isinstance(value, str):
        try:
            return uuid.UUID(value)
        except ValueError:
            return None
    return None


def _positive_int(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        return None
    return value


def _non_negative_int(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None
    return value


def _match(value: object, pattern: re.Pattern[str]) -> str | None:
    if not isinstance(value, str) or not pattern.fullmatch(value):
        return None
    return value


def _safe_id(value: object) -> str | None:
    if not isinstance(value, str) or "@" in value or not _SAFE_ID.fullmatch(value):
        return None
    return value


def _safe_reason(value: object) -> str | None:
    if not isinstance(value, str) or not value:
        return None
    if _SAFE_TOKEN.fullmatch(value):
        return value
    if value.startswith(_STEP_FAILURE_PREFIX):
        code = value[len(_STEP_FAILURE_PREFIX) :]
        if _SAFE_TOKEN.fullmatch(code):
            return code
    return None


def _run_status(value: object) -> RunStatus | None:
    if not isinstance(value, str):
        return None
    try:
        return RunStatus(value)
    except ValueError:
        return None


def _review_decision(value: object) -> ReviewDecision | None:
    if not isinstance(value, str):
        return None
    try:
        return ReviewDecision(value)
    except ValueError:
        return None
