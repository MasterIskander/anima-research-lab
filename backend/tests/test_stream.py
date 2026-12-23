import json
import threading
import time
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.application.events import record_event
from app.application.runs import RunDraft, TransitionDraft, create_run, transition_run
from app.application import stream as stream_module
from app.application.stream import active_stream_count
from app.core.config import settings
from app.demonstration.service import (
    approve_demonstration,
    execute_demonstration,
    prepare_demonstration,
    review_demonstration,
)
from app.domain.events import EventDraft
from app.domain.runs import RunStatus
from app.infrastructure.models import ResearchEvent, ResearchQuestion, ResearchRun


WHEN = datetime(2026, 8, 7, 9, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def isolated_stream(session: Session, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr(settings, "stream_poll_interval_seconds", 0.05)
    session.rollback()
    session.execute(text("DELETE FROM research_run_steps"))
    session.execute(text("DELETE FROM research_runs"))
    session.execute(text("DELETE FROM agent_role_assignments"))
    session.execute(text("DELETE FROM agent_model_profiles"))
    session.execute(text("DELETE FROM agents"))
    session.execute(text("TRUNCATE TABLE research_events"))
    session.commit()
    yield


def _question_id(session: Session) -> uuid.UUID:
    question_id = session.scalar(
        select(ResearchQuestion.id).where(ResearchQuestion.slug == "operational-evidence-criteria")
    )
    assert question_id is not None
    return question_id


def _create_run(session: Session, title: str = "Stream run") -> ResearchRun:
    run = create_run(
        session,
        RunDraft(
            question_id=_question_id(session),
            title=title,
            objective="Observe recorded events.",
            created_by_type="human",
            created_by_id="ada",
            occurred_at=WHEN,
        ),
    )
    session.commit()
    return run


def _cancel(session: Session, run: ResearchRun) -> None:
    transition_run(
        session,
        TransitionDraft(
            run_id=run.id,
            target=RunStatus.CANCELLED,
            actor_type="human",
            actor_id="ada",
            occurred_at=WHEN,
            failure_reason="The stream test closed the run.",
        ),
    )
    session.commit()


def _complete_run(session: Session) -> ResearchRun:
    prepare_demonstration(session, actor_id="ada", occurred_at=WHEN)
    approve_demonstration(session, actor_id="ada", occurred_at=WHEN)
    execute_demonstration(session)
    run = review_demonstration(
        session,
        actor_id="ada",
        decision="inconclusive",
        occurred_at=WHEN,
    )
    session.commit()
    return run


def _parse_sse(body: str) -> tuple[list[dict], list[str]]:
    events: list[dict] = []
    comments: list[str] = []
    current: dict[str, str] = {}
    for raw in body.splitlines():
        if raw.startswith(":"):
            comments.append(raw)
            continue
        if raw == "":
            if current:
                events.append(current)
                current = {}
            continue
        key, _, value = raw.partition(":")
        current[key] = value.lstrip()
    if current:
        events.append(current)
    parsed = []
    for item in events:
        parsed.append(
            {
                "id": item.get("id"),
                "event": item.get("event"),
                "data": json.loads(item["data"]) if "data" in item else None,
            }
        )
    return parsed, comments


def _read_stream(client, url: str, headers: dict[str, str] | None = None) -> tuple[int, str, str]:
    with client.stream("GET", url, headers=headers or {}) as response:
        body = "".join(response.iter_text())
        return response.status_code, response.headers.get("content-type", ""), body


def test_existing_run_opens_an_sse_stream(session: Session, client):
    run = _complete_run(session)
    status, content_type, body = _read_stream(client, f"/api/v1/runs/{run.id}/stream")
    assert status == 200
    assert content_type.startswith("text/event-stream")
    events, _comments = _parse_sse(body)
    assert events
    assert all(item["event"] == "research_event" for item in events)


def test_unknown_run_returns_404(client):
    response = client.get("/api/v1/runs/00000000-0000-4000-8000-000000000000/stream")
    assert response.status_code == 404


def test_stream_contains_only_events_for_the_requested_run(session: Session, client):
    first = _complete_run(session)
    second = _create_run(session, title="Other run")
    _status, _type, body = _read_stream(client, f"/api/v1/runs/{first.id}/stream")
    events, _comments = _parse_sse(body)
    ids = {item["id"] for item in events}
    other_ids = {
        str(event_id)
        for event_id in session.scalars(
            select(ResearchEvent.id).where(ResearchEvent.subject_id == second.id)
        )
    }
    assert ids
    assert ids.isdisjoint(other_ids)


def test_stream_events_are_in_recorded_order(session: Session, client):
    run = _complete_run(session)
    stored = session.scalars(
        select(ResearchEvent)
        .where(ResearchEvent.subject_id == run.id)
        .order_by(ResearchEvent.recorded_at.asc(), ResearchEvent.id.asc())
    ).all()
    _status, _type, body = _read_stream(client, f"/api/v1/runs/{run.id}/stream")
    events, _comments = _parse_sse(body)
    assert [item["id"] for item in events] == [str(event.id) for event in stored]


def test_first_connection_replays_history(session: Session, client):
    run = _complete_run(session)
    stored_count = session.scalar(
        select(func.count()).select_from(ResearchEvent).where(ResearchEvent.subject_id == run.id)
    )
    _status, _type, body = _read_stream(client, f"/api/v1/runs/{run.id}/stream")
    events, _comments = _parse_sse(body)
    assert len(events) == stored_count
    assert events[0]["data"]["event_type"] == "research.run.created"


def test_after_event_id_limits_replay(session: Session, client):
    run = _complete_run(session)
    stored = session.scalars(
        select(ResearchEvent)
        .where(ResearchEvent.subject_id == run.id)
        .order_by(ResearchEvent.recorded_at.asc(), ResearchEvent.id.asc())
    ).all()
    cursor = stored[2]
    _status, _type, body = _read_stream(
        client,
        f"/api/v1/runs/{run.id}/stream?after_event_id={cursor.id}",
    )
    events, _comments = _parse_sse(body)
    assert [item["id"] for item in events] == [str(event.id) for event in stored[3:]]


def test_last_event_id_restores_the_stream(session: Session, client):
    run = _complete_run(session)
    stored = session.scalars(
        select(ResearchEvent)
        .where(ResearchEvent.subject_id == run.id)
        .order_by(ResearchEvent.recorded_at.asc(), ResearchEvent.id.asc())
    ).all()
    cursor = stored[4]
    _status, _type, body = _read_stream(
        client,
        f"/api/v1/runs/{run.id}/stream",
        headers={"Last-Event-ID": str(cursor.id)},
    )
    events, _comments = _parse_sse(body)
    assert [item["id"] for item in events] == [str(event.id) for event in stored[5:]]


def test_cursor_from_another_run_is_rejected(session: Session, client):
    first = _create_run(session, title="First")
    second = _create_run(session, title="Second")
    foreign = session.scalar(select(ResearchEvent).where(ResearchEvent.subject_id == second.id))
    assert foreign is not None
    response = client.get(f"/api/v1/runs/{first.id}/stream?after_event_id={foreign.id}")
    assert response.status_code == 400
    assert "does not belong to this run" in response.json()["detail"]


def test_invalid_cursor_is_rejected(session: Session, client):
    run = _create_run(session)
    missing = client.get(
        f"/api/v1/runs/{run.id}/stream?after_event_id=00000000-0000-4000-8000-000000000099"
    )
    assert missing.status_code == 400
    malformed = client.get(
        f"/api/v1/runs/{run.id}/stream",
        headers={"Last-Event-ID": "not-a-uuid"},
    )
    assert malformed.status_code == 400
    bad_query = client.get(f"/api/v1/runs/{run.id}/stream?after_event_id=not-a-uuid")
    assert bad_query.status_code == 400


def test_events_with_the_same_recorded_at_are_not_lost(session: Session, client):
    run = _create_run(session)
    stamp = datetime(2026, 8, 7, 10, 0, tzinfo=UTC)
    first_id = uuid.UUID("00000000-0000-4000-8000-000000000001")
    second_id = uuid.UUID("00000000-0000-4000-8000-000000000002")
    session.execute(
        text(
            """
            INSERT INTO research_events (
                id, event_type, schema_version, occurred_at, recorded_at,
                actor_type, actor_id, subject_type, subject_id, payload
            ) VALUES
            (:first_id, 'research.run.note_recorded', 1, :stamp, :stamp,
             'system', 'research-runtime', 'research_run', :run_id, '{}'::jsonb),
            (:second_id, 'research.run.note_recorded', 1, :stamp, :stamp,
             'system', 'research-runtime', 'research_run', :run_id, '{}'::jsonb)
            """
        ),
        {
            "first_id": first_id,
            "second_id": second_id,
            "stamp": stamp,
            "run_id": run.id,
        },
    )
    session.commit()
    _cancel(session, run)
    _status, _type, body = _read_stream(client, f"/api/v1/runs/{run.id}/stream")
    events, _comments = _parse_sse(body)
    ids = [item["id"] for item in events]
    assert str(first_id) in ids
    assert str(second_id) in ids
    assert ids.index(str(first_id)) < ids.index(str(second_id))


def test_new_events_appear_on_an_open_stream(session: Session, client):
    run = _create_run(session)
    received: list[str] = []
    started = threading.Event()

    def consume() -> None:
        try:
            with client.stream("GET", f"/api/v1/runs/{run.id}/stream") as response:
                started.set()
                for line in response.iter_lines():
                    if line.startswith("id:"):
                        received.append(line.split(":", 1)[1].strip())
        except Exception:
            return

    worker = threading.Thread(target=consume)
    worker.start()
    assert started.wait(2)
    time.sleep(0.1)
    event = record_event(
        session,
        EventDraft(
            event_type="research.run.note_recorded",
            schema_version=1,
            occurred_at=WHEN,
            actor_type="system",
            actor_id="research-runtime",
            subject_type="research_run",
            subject_id=run.id,
            payload={"phase": "created"},
        ),
    )
    session.commit()
    _cancel(session, run)
    worker.join(3)
    assert str(event.id) in received
    assert not worker.is_alive()


def test_heartbeat_has_no_event_id_and_does_not_write_the_ledger(session: Session, client):
    run = _create_run(session)
    before = session.scalar(select(func.count()).select_from(ResearchEvent))
    comments: list[str] = []
    started = threading.Event()

    def consume() -> None:
        try:
            with client.stream("GET", f"/api/v1/runs/{run.id}/stream") as response:
                started.set()
                for line in response.iter_lines():
                    if line.startswith(":"):
                        comments.append(line)
                        break
        except Exception:
            return

    worker = threading.Thread(target=consume)
    worker.start()
    assert started.wait(2)
    worker.join(3)
    session.expire_all()
    after = session.scalar(select(func.count()).select_from(ResearchEvent))
    assert comments
    assert comments[0].startswith(":")
    assert "id:" not in comments[0]
    assert after == before
    _cancel(session, run)
    worker.join(1)


def test_terminal_run_ends_the_stream_after_stored_events(session: Session, client):
    run = _complete_run(session)
    started = time.monotonic()
    _status, _type, body = _read_stream(client, f"/api/v1/runs/{run.id}/stream")
    elapsed = time.monotonic() - started
    events, comments = _parse_sse(body)
    assert events[-1]["data"]["event_type"] == "research.run.completed"
    assert comments == []
    assert elapsed < 2


def test_sse_projection_hides_forbidden_fields_and_raw_payload(session: Session, client):
    run = _complete_run(session)
    _status, _type, body = _read_stream(client, f"/api/v1/runs/{run.id}/stream")
    events, _comments = _parse_sse(body)
    forbidden = {
        "payload",
        "system_prompt",
        "chain_of_thought",
        "input_payload",
        "output_payload",
        "traceback",
        "secret",
    }
    for item in events:
        data = item["data"]
        assert forbidden.isdisjoint(data)
        assert "payload" not in data
        encoded = json.dumps(data)
        assert "system_prompt" not in encoded
        assert "chain_of_thought" not in encoded
    completed = next(item["data"] for item in events if item["data"]["event_type"] == "research.run.step_completed")
    assert completed["step_id"]
    assert completed["provider_key"] == "mock"
    assert "profile_id" not in completed


def test_last_event_id_wins_over_an_invalid_query_cursor(session: Session, client):
    run = _complete_run(session)
    stored = session.scalars(
        select(ResearchEvent)
        .where(ResearchEvent.subject_id == run.id)
        .order_by(ResearchEvent.recorded_at.asc(), ResearchEvent.id.asc())
    ).all()
    _status, _type, body = _read_stream(
        client,
        f"/api/v1/runs/{run.id}/stream?after_event_id=not-a-uuid",
        headers={"Last-Event-ID": str(stored[1].id)},
    )
    events, _comments = _parse_sse(body)
    assert [item["id"] for item in events] == [str(event.id) for event in stored[2:]]


def test_invalid_last_event_id_is_not_replaced_by_query_cursor(session: Session, client):
    run = _complete_run(session)
    stored = session.scalars(
        select(ResearchEvent)
        .where(ResearchEvent.subject_id == run.id)
        .order_by(ResearchEvent.recorded_at.asc(), ResearchEvent.id.asc())
    ).all()
    response = client.get(
        f"/api/v1/runs/{run.id}/stream?after_event_id={stored[0].id}",
        headers={"Last-Event-ID": "not-a-uuid"},
    )
    assert response.status_code == 400


def test_missing_cursors_replay_from_the_start(session: Session, client):
    run = _complete_run(session)
    stored_count = session.scalar(
        select(func.count()).select_from(ResearchEvent).where(ResearchEvent.subject_id == run.id)
    )
    _status, _type, body = _read_stream(client, f"/api/v1/runs/{run.id}/stream")
    events, _comments = _parse_sse(body)
    assert len(events) == stored_count


def test_terminal_commit_between_status_and_events_is_not_lost(
    session: Session, client, monkeypatch: pytest.MonkeyPatch
):
    prepare_demonstration(session, actor_id="ada", occurred_at=WHEN)
    approve_demonstration(session, actor_id="ada", occurred_at=WHEN)
    run = execute_demonstration(session)
    session.commit()
    original = stream_module.run_status_is_terminal
    fired = {"done": False}

    def status_then_finish(db, run_id):
        terminal = original(db, run_id)
        if fired["done"]:
            return terminal
        fired["done"] = True
        review_demonstration(
            session,
            actor_id="ada",
            decision="inconclusive",
            occurred_at=WHEN,
        )
        session.commit()
        return terminal

    monkeypatch.setattr(stream_module, "run_status_is_terminal", status_then_finish)
    _status, _type, body = _read_stream(client, f"/api/v1/runs/{run.id}/stream")
    events, _comments = _parse_sse(body)
    assert any(item["data"]["event_type"] == "research.run.completed" for item in events)
    assert events[-1]["data"]["event_type"] == "research.run.completed"


def test_unsafe_projection_values_are_omitted(session: Session, client):
    run = _create_run(session)
    unsafe_id = uuid.uuid4()
    session.execute(
        text(
            """
            INSERT INTO research_events (
                id, event_type, schema_version, occurred_at, actor_type, actor_id,
                subject_type, subject_id, payload
            ) VALUES
            (:unsafe_id, 'research.run.note_recorded', 1, NOW(), 'human', 'ada@example.com',
             'research_run', :run_id,
             '{"phase": "not a phase", "provider_key": "mock key", "model_key": "mock sim",
               "reviewer_id": "reviewer with spaces"}'::jsonb),
            (gen_random_uuid(), 'Not An Event', 1, NOW(), 'system', 'research-runtime',
             'research_run', :run_id, '{}'::jsonb)
            """
        ),
        {"unsafe_id": unsafe_id, "run_id": run.id},
    )
    session.commit()
    _cancel(session, run)
    _status, _type, body = _read_stream(client, f"/api/v1/runs/{run.id}/stream")
    events, _comments = _parse_sse(body)
    encoded = json.dumps([item["data"] for item in events])
    assert "ada@example.com" not in encoded
    assert "mock key" not in encoded
    assert "mock sim" not in encoded
    assert "not a phase" not in encoded
    assert "reviewer with spaces" not in encoded
    assert "Not An Event" not in encoded
    note = next(item["data"] for item in events if item["id"] == str(unsafe_id))
    assert "actor_id" not in note
    assert "provider_key" not in note
    assert "model_key" not in note
    assert "phase" not in note
    assert "reviewer_id" not in note


def test_concurrent_run_writes_keep_cursor_order(session: Session, client, migrated_database: str):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    run = _create_run(session)
    engine = create_engine(migrated_database, pool_pre_ping=True)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    first_written = threading.Event()
    release_first = threading.Event()
    second_done = threading.Event()

    def write_first() -> None:
        db = factory()
        try:
            record_event(
                db,
                EventDraft(
                    event_type="research.run.note_recorded",
                    schema_version=1,
                    occurred_at=WHEN,
                    actor_type="system",
                    actor_id="research-runtime",
                    subject_type="research_run",
                    subject_id=run.id,
                    payload={"phase": "created"},
                ),
            )
            first_written.set()
            release_first.wait(2)
            db.commit()
        finally:
            db.close()

    def write_second() -> None:
        first_written.wait(2)
        db = factory()
        try:
            record_event(
                db,
                EventDraft(
                    event_type="research.run.note_recorded",
                    schema_version=1,
                    occurred_at=WHEN,
                    actor_type="system",
                    actor_id="research-runtime",
                    subject_type="research_run",
                    subject_id=run.id,
                    payload={"phase": "created"},
                ),
            )
            db.commit()
            second_done.set()
        finally:
            db.close()

    first = threading.Thread(target=write_first)
    second = threading.Thread(target=write_second)
    first.start()
    second.start()
    assert first_written.wait(2)
    time.sleep(0.2)
    assert not second_done.is_set()
    release_first.set()
    first.join(3)
    second.join(3)
    assert second_done.is_set()
    stored = session.scalars(
        select(ResearchEvent)
        .where(
            ResearchEvent.subject_id == run.id,
            ResearchEvent.event_type == "research.run.note_recorded",
        )
        .order_by(ResearchEvent.recorded_at.asc(), ResearchEvent.id.asc())
    ).all()
    assert len(stored) == 2
    assert stored[0].recorded_at <= stored[1].recorded_at
    _cancel(session, run)
    _status, _type, body = _read_stream(client, f"/api/v1/runs/{run.id}/stream")
    events, _comments = _parse_sse(body)
    ids = [item["id"] for item in events]
    assert ids.index(str(stored[0].id)) < ids.index(str(stored[1].id))
    engine.dispose()


def test_two_streams_can_read_the_same_run(session: Session, client):
    run = _complete_run(session)
    first = _read_stream(client, f"/api/v1/runs/{run.id}/stream")
    second = _read_stream(client, f"/api/v1/runs/{run.id}/stream")
    first_events, _ = _parse_sse(first[2])
    second_events, _ = _parse_sse(second[2])
    assert [item["id"] for item in first_events] == [item["id"] for item in second_events]
    assert active_stream_count() == 0


def test_terminal_event_is_last_for_a_completed_demonstration(session: Session, client):
    run = _complete_run(session)
    stored = session.scalars(
        select(ResearchEvent)
        .where(ResearchEvent.subject_id == run.id)
        .order_by(ResearchEvent.recorded_at.asc(), ResearchEvent.id.asc())
    ).all()
    assert stored[-1].event_type == "research.run.completed"
    _status, _type, body = _read_stream(client, f"/api/v1/runs/{run.id}/stream")
    events, _comments = _parse_sse(body)
    assert events[-1]["data"]["event_type"] == "research.run.completed"


def test_client_disconnect_releases_the_stream(session: Session, client):
    run = _create_run(session)
    assert active_stream_count() == 0
    with client.stream("GET", f"/api/v1/runs/{run.id}/stream") as response:
        next(response.iter_lines())
        assert active_stream_count() == 1
    deadline = time.monotonic() + 2
    while time.monotonic() < deadline and active_stream_count() != 0:
        time.sleep(0.05)
    assert active_stream_count() == 0
    _cancel(session, run)
