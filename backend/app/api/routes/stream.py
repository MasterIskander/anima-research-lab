import asyncio
import uuid
from collections.abc import AsyncIterator

from fastapi import APIRouter, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse

from app.api.dependencies import SessionFactory, SessionFactoryDep
from app.application.stream import (
    BATCH_SIZE,
    StreamCursor,
    StreamCursorError,
    begin_stream,
    encode_sse,
    end_stream,
    heartbeat_comment,
    poll_run_events,
    resolve_cursor,
    run_exists,
)
from app.core.config import settings


router = APIRouter(prefix="/api/v1", tags=["stream"])


@router.get(
    "/runs/{run_id}/stream",
    summary="Stream research events for one run",
    description=(
        "Server-Sent Events for one research run. "
        "The persisted ledger remains the source of truth. "
        "The stream sends a public-safe projection and does not write events."
    ),
)
async def stream_run_events(
    run_id: uuid.UUID,
    request: Request,
    factory: SessionFactoryDep,
    after_event_id: str | None = Query(default=None),
) -> StreamingResponse:
    cursor = await asyncio.to_thread(_prepare_cursor, factory, run_id, request, after_event_id)
    return StreamingResponse(
        _event_stream(request, factory, run_id, cursor),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


def _prepare_cursor(
    factory: SessionFactory,
    run_id: uuid.UUID,
    request: Request,
    after_event_id: str | None,
) -> StreamCursor | None:
    session = factory()
    try:
        if not run_exists(session, run_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Research run not found")
        cursor_id = _cursor_id(request, after_event_id)
        if cursor_id is None:
            return None
        try:
            return resolve_cursor(session, run_id, cursor_id)
        except StreamCursorError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    finally:
        session.close()


def _cursor_id(request: Request, after_event_id: str | None) -> uuid.UUID | None:
    header = request.headers.get("last-event-id")
    if header is not None and header != "":
        try:
            return uuid.UUID(header)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Last-Event-ID must be an event UUID",
            ) from exc
    if after_event_id is None or after_event_id == "":
        return None
    try:
        return uuid.UUID(after_event_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="after_event_id must be an event UUID",
        ) from exc


async def _event_stream(
    request: Request,
    factory: SessionFactory,
    run_id: uuid.UUID,
    cursor: StreamCursor | None,
) -> AsyncIterator[str]:
    begin_stream()
    seen: set[uuid.UUID] = set()
    try:
        current = cursor
        while True:
            if await request.is_disconnected():
                return
            batch, current, finished = await asyncio.to_thread(
                poll_run_events, factory, run_id, current
            )
            sent = False
            for event in batch:
                if event.id in seen:
                    continue
                seen.add(event.id)
                yield encode_sse(event)
                sent = True
            if finished:
                return
            if len(batch) == BATCH_SIZE:
                continue
            if not sent:
                yield heartbeat_comment()
            await asyncio.sleep(settings.stream_poll_interval_seconds)
    finally:
        end_stream()
