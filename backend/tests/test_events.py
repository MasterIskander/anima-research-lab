import uuid
from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from app.application.events import record_event
from app.domain.events import ActorType, EventDraft, EventRecordError, validate_event_input
from app.infrastructure.models import ResearchEvent


@pytest.fixture(autouse=True)
def isolated_events(session: Session) -> Iterator[None]:
    session.rollback()
    session.execute(text("TRUNCATE TABLE research_events"))
    session.commit()
    yield


def _draft(**overrides: object) -> EventDraft:
    values: dict[str, object] = {
        "event_type": "research.question.created",
        "schema_version": 1,
        "occurred_at": datetime(2026, 6, 1, 12, 0, tzinfo=UTC),
        "actor_type": ActorType.SYSTEM,
        "subject_type": "research.question",
        "payload": {},
    }
    values.update(overrides)
    return EventDraft(**values)


def _row(**overrides: object) -> ResearchEvent:
    values: dict[str, object] = {
        "event_type": "research.question.created",
        "schema_version": 1,
        "occurred_at": datetime(2026, 6, 1, 12, 0, tzinfo=UTC),
        "actor_type": ActorType.SYSTEM,
        "subject_type": "research.question",
        "payload": {},
    }
    values.update(overrides)
    return ResearchEvent(**values)


def test_event_list_is_empty(client, session: Session):
    response = client.get("/api/v1/events")

    assert response.status_code == 200
    assert response.json() == {"items": []}
    assert session.scalar(select(func.count()).select_from(ResearchEvent)) == 0


def test_record_event_and_read_it_back(client, session: Session):
    event_id = uuid.uuid4()
    subject_id = uuid.uuid4()
    correlation_id = uuid.uuid4()
    occurred_at = datetime(2026, 6, 1, 12, 30, tzinfo=UTC)
    event = record_event(
        session,
        _draft(
            event_id=event_id,
            occurred_at=occurred_at,
            actor_type="human",
            actor_id=None,
            subject_id=subject_id,
            correlation_id=correlation_id,
            payload={"note": "Question registered without a backfilled history."},
        ),
    )
    session.commit()

    detail = client.get(f"/api/v1/events/{event.id}")

    assert detail.status_code == 200
    body = detail.json()
    assert body["id"] == str(event_id)
    assert body["event_type"] == "research.question.created"
    assert body["schema_version"] == 1
    assert body["actor_type"] == "human"
    assert body["actor_id"] is None
    assert body["subject_type"] == "research.question"
    assert body["subject_id"] == str(subject_id)
    assert body["correlation_id"] == str(correlation_id)
    assert body["causation_id"] is None
    assert body["payload"] == {"note": "Question registered without a backfilled history."}
    assert body["occurred_at"].startswith("2026-06-01T12:30:00")
    assert body["recorded_at"]
    assert event.recorded_at is not None


def test_unknown_event_returns_404(client):
    missing = uuid.uuid4()

    assert client.get(f"/api/v1/events/{missing}").status_code == 404
    assert client.get(f"/api/v1/events/{missing}/caused-events").status_code == 404


def test_filters_by_event_type_actor_subject_and_correlation(client, session: Session):
    subject_id = uuid.uuid4()
    correlation_id = uuid.uuid4()
    matching = record_event(
        session,
        _draft(
            event_type="research.claim.registered",
            actor_type=ActorType.HUMAN,
            actor_id="ada",
            subject_type="research.claim",
            subject_id=subject_id,
            correlation_id=correlation_id,
        ),
    )
    record_event(
        session,
        _draft(
            event_type="research.evidence.registered",
            actor_type=ActorType.AGENT,
            actor_id="scribe",
            subject_type="research.evidence",
            subject_id=uuid.uuid4(),
            correlation_id=uuid.uuid4(),
        ),
    )
    session.commit()

    by_type = client.get("/api/v1/events", params={"event_type": "research.claim.registered"})
    by_actor = client.get("/api/v1/events", params={"actor_type": "human", "actor_id": "ada"})
    by_subject = client.get(
        "/api/v1/events",
        params={"subject_type": "research.claim", "subject_id": str(subject_id)},
    )
    by_correlation = client.get("/api/v1/events", params={"correlation_id": str(correlation_id)})
    by_other_actor = client.get("/api/v1/events", params={"actor_type": "external"})

    assert [item["id"] for item in by_type.json()["items"]] == [str(matching.id)]
    assert [item["id"] for item in by_actor.json()["items"]] == [str(matching.id)]
    assert [item["id"] for item in by_subject.json()["items"]] == [str(matching.id)]
    assert [item["id"] for item in by_correlation.json()["items"]] == [str(matching.id)]
    assert by_other_actor.status_code == 200
    assert by_other_actor.json() == {"items": []}


def test_date_range_filters_occurred_at(client, session: Session):
    early = record_event(
        session,
        _draft(occurred_at=datetime(2026, 6, 1, 10, 0, tzinfo=UTC)),
    )
    middle = record_event(
        session,
        _draft(occurred_at=datetime(2026, 6, 1, 11, 0, tzinfo=UTC)),
    )
    late = record_event(
        session,
        _draft(occurred_at=datetime(2026, 6, 1, 12, 0, tzinfo=UTC)),
    )
    session.commit()

    window = client.get(
        "/api/v1/events",
        params={"since": "2026-06-01T11:00:00Z", "until": "2026-06-01T11:00:00Z"},
    )
    after = client.get("/api/v1/events", params={"since": "2026-06-01T11:00:00Z"})
    before = client.get("/api/v1/events", params={"until": "2026-06-01T10:00:00Z"})

    assert [item["id"] for item in window.json()["items"]] == [str(middle.id)]
    assert {item["id"] for item in after.json()["items"]} == {str(middle.id), str(late.id)}
    assert [item["id"] for item in before.json()["items"]] == [str(early.id)]


def test_invalid_date_ranges_are_rejected(client):
    reversed_range = client.get(
        "/api/v1/events",
        params={"since": "2026-06-02T00:00:00Z", "until": "2026-06-01T00:00:00Z"},
    )
    naive = client.get("/api/v1/events", params={"since": "2026-06-01T00:00:00"})
    invalid = client.get("/api/v1/events", params={"until": "yesterday"})

    assert reversed_range.status_code == 422
    assert reversed_range.json()["detail"] == "until must not be earlier than since"
    assert naive.status_code == 422
    assert invalid.status_code == 422


def test_pagination_is_deterministic(client, session: Session):
    first = uuid.UUID("00000000-0000-4000-8000-000000000001")
    second = uuid.UUID("00000000-0000-4000-8000-000000000002")
    third = uuid.UUID("00000000-0000-4000-8000-000000000003")
    rows = (
        (first, datetime(2026, 1, 1, tzinfo=UTC)),
        (third, datetime(2026, 1, 1, tzinfo=UTC)),
        (second, datetime(2026, 2, 1, tzinfo=UTC)),
    )
    for event_id, recorded_at in rows:
        session.add(
            _row(
                id=event_id,
                occurred_at=recorded_at,
                recorded_at=recorded_at,
            )
        )
    session.commit()

    full = client.get("/api/v1/events")
    page = client.get("/api/v1/events", params={"limit": 2, "offset": 0})
    rest = client.get("/api/v1/events", params={"limit": 2, "offset": 2})

    assert [item["id"] for item in full.json()["items"]] == [
        str(second),
        str(first),
        str(third),
    ]
    assert [item["id"] for item in page.json()["items"]] == [str(second), str(first)]
    assert [item["id"] for item in rest.json()["items"]] == [str(third)]


def test_caused_events_follow_the_causation_reference(client, session: Session):
    cause = record_event(session, _draft(event_type="research.claim.registered"))
    session.commit()
    child = record_event(
        session,
        _draft(
            event_type="research.claim_evidence.linked",
            causation_id=cause.id,
            occurred_at=datetime(2026, 6, 1, 13, 0, tzinfo=UTC),
        ),
    )
    record_event(session, _draft(event_type="research.evidence.registered"))
    session.commit()

    caused = client.get(f"/api/v1/events/{cause.id}/caused-events")

    assert caused.status_code == 200
    assert [item["id"] for item in caused.json()["items"]] == [str(child.id)]
    assert caused.json()["items"][0]["causation_id"] == str(cause.id)


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"schema_version": 0}, "schema_version must be a positive integer"),
        ({"schema_version": -1}, "schema_version must be a positive integer"),
        ({"schema_version": True}, "schema_version must be a positive integer"),
        ({"schema_version": "1"}, "schema_version must be a positive integer"),
        ({"actor_type": "oracle"}, "actor_type is not recognized"),
        ({"payload": ["not", "an", "object"]}, "payload must be a JSON object"),
        ({"payload": "note"}, "payload must be a JSON object"),
        ({"causation_id": uuid.uuid4()}, "The causation reference does not exist"),
    ],
)
def test_invalid_event_input_is_rejected(session: Session, overrides: dict, message: str):
    with pytest.raises(EventRecordError, match=message):
        record_event(session, _draft(**overrides))
    session.commit()

    assert session.scalar(select(func.count()).select_from(ResearchEvent)) == 0


def test_restricted_payload_is_rejected(session: Session):
    with pytest.raises(EventRecordError, match="restricted information"):
        record_event(session, _draft(payload={"api_key": "not-stored", "note": "hidden"}))
    session.commit()

    assert session.scalar(select(func.count()).select_from(ResearchEvent)) == 0


def test_duplicate_event_id_does_not_overwrite(session: Session):
    event_id = uuid.uuid4()
    record_event(session, _draft(event_id=event_id, payload={"note": "first"}))
    session.commit()

    with pytest.raises(EventRecordError, match="already exists"):
        record_event(session, _draft(event_id=event_id, payload={"note": "second"}))
    session.commit()

    stored = session.get(ResearchEvent, event_id)
    assert stored is not None
    assert stored.payload == {"note": "first"}


def test_self_causation_is_rejected(session: Session):
    event_id = uuid.uuid4()

    with pytest.raises(EventRecordError, match="cannot cause itself"):
        record_event(session, _draft(event_id=event_id, causation_id=event_id))


def test_naive_occurred_at_is_rejected(session: Session):
    with pytest.raises(EventRecordError, match="timezone-aware"):
        record_event(session, _draft(occurred_at=datetime(2026, 6, 1, 12, 0)))


def test_database_rejects_update_and_delete(session: Session):
    event = record_event(session, _draft())
    session.commit()

    with pytest.raises(DBAPIError, match="append-only"):
        session.execute(
            text("UPDATE research_events SET event_type = 'research.question.updated' WHERE id = :id"),
            {"id": event.id},
        )
    session.rollback()

    with pytest.raises(DBAPIError, match="append-only"):
        session.execute(text("DELETE FROM research_events WHERE id = :id"), {"id": event.id})
    session.rollback()

    stored = session.get(ResearchEvent, event.id)
    assert stored is not None
    assert stored.event_type == "research.question.created"


def test_database_rejects_invalid_schema_version_and_payload(session: Session):
    session.add(_row(schema_version=0))
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()

    session.add(_row(payload=["not-an-object"]))
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


def test_event_writes_are_not_exposed(client):
    missing = uuid.uuid4()

    assert client.post("/api/v1/events", json={}).status_code == 405
    assert client.delete(f"/api/v1/events/{missing}").status_code == 405


def test_registry_health_and_readiness_remain_available(client):
    programmes = client.get("/api/v1/programmes")
    projects = client.get("/api/v1/projects")
    questions = client.get("/api/v1/questions")

    assert programmes.status_code == 200
    assert any(item["slug"] == "project-sentience" for item in programmes.json()["items"])
    assert projects.status_code == 200
    assert questions.status_code == 200
    assert any(
        item["slug"] == "operational-evidence-criteria" for item in questions.json()["items"]
    )
    assert client.get("/api/v1/hypotheses").status_code == 200
    assert client.get("/api/v1/claims").status_code == 200
    assert client.get("/api/v1/evidence").status_code == 200
    assert client.get("/health").json()["status"] == "ok"
    ready = client.get("/ready")
    assert ready.status_code == 200
    assert ready.json()["database"] == "connected"


def test_event_count_is_zero_for_an_empty_ledger(client):
    response = client.get("/api/v1/events/count")

    assert response.status_code == 200
    assert response.json() == {"count": 0}


def test_event_count_follows_the_same_filters_as_the_list(client, session: Session):
    subject_id = uuid.uuid4()
    correlation_id = uuid.uuid4()
    record_event(
        session,
        _draft(
            event_type="research.claim.registered",
            actor_type=ActorType.HUMAN,
            actor_id="ada",
            subject_type="research.claim",
            subject_id=subject_id,
            correlation_id=correlation_id,
            occurred_at=datetime(2026, 6, 1, 10, 0, tzinfo=UTC),
        ),
    )
    record_event(
        session,
        _draft(
            event_type="research.claim.registered",
            actor_type=ActorType.HUMAN,
            actor_id="ada",
            subject_type="research.claim",
            subject_id=subject_id,
            correlation_id=correlation_id,
            occurred_at=datetime(2026, 6, 1, 11, 0, tzinfo=UTC),
        ),
    )
    record_event(
        session,
        _draft(
            event_type="research.evidence.registered",
            actor_type=ActorType.AGENT,
            actor_id="scribe",
            subject_type="research.evidence",
            occurred_at=datetime(2026, 6, 1, 12, 0, tzinfo=UTC),
        ),
    )
    session.commit()

    assert client.get("/api/v1/events/count").json() == {"count": 3}
    assert client.get(
        "/api/v1/events/count",
        params={"event_type": "research.claim.registered"},
    ).json() == {"count": 2}
    assert client.get(
        "/api/v1/events/count",
        params={"actor_type": "human", "actor_id": "ada"},
    ).json() == {"count": 2}
    assert client.get(
        "/api/v1/events/count",
        params={"subject_type": "research.claim", "subject_id": str(subject_id)},
    ).json() == {"count": 2}
    assert client.get(
        "/api/v1/events/count",
        params={"correlation_id": str(correlation_id)},
    ).json() == {"count": 2}
    assert client.get(
        "/api/v1/events/count",
        params={"since": "2026-06-01T11:00:00Z", "until": "2026-06-01T11:00:00Z"},
    ).json() == {"count": 1}
    assert client.get("/api/v1/events/count", params={"actor_type": "external"}).json() == {
        "count": 0
    }
    reversed_range = client.get(
        "/api/v1/events/count",
        params={"since": "2026-06-02T00:00:00Z", "until": "2026-06-01T00:00:00Z"},
    )
    assert reversed_range.status_code == 422


def test_event_count_does_not_follow_list_pagination(client, session: Session):
    session.add_all(_row() for _ in range(101))
    session.commit()

    counted = client.get("/api/v1/events/count", params={"limit": 1, "offset": 50})
    listed = client.get("/api/v1/events", params={"limit": 100, "offset": 0})

    assert counted.status_code == 200
    assert counted.json() == {"count": 101}
    assert len(listed.json()["items"]) == 100


@pytest.mark.parametrize(
    "payload",
    [
        {"api_key": "hidden"},
        {"API_KEY": "hidden"},
        {"apiKey": "hidden"},
        {"x-api-key": "hidden"},
        {"my_api_key": "hidden"},
        {"systemPrompt": "hidden"},
        {"internal_reasoning": "hidden"},
        {"meta": {"password": "hidden"}},
        {"steps": [{"credential": "hidden"}]},
        {"outer": {"list": [{"deep": {"chain_of_thought": "hidden"}}]}},
    ],
)
def test_restricted_payload_keys_are_rejected_anywhere_in_the_structure(payload: dict):
    with pytest.raises(EventRecordError, match="restricted information"):
        validate_event_input(_draft(payload=payload))


def test_payload_string_values_are_not_scanned():
    validated = validate_event_input(_draft(payload={"note": "api_key password secret"}))

    assert validated.payload == {"note": "api_key password secret"}


def test_database_rejects_self_causation_and_allows_a_real_cause(session: Session):
    cause = record_event(session, _draft(event_type="research.claim.registered"))
    session.commit()
    child = record_event(
        session,
        _draft(event_type="research.claim_evidence.linked", causation_id=cause.id),
    )
    session.commit()

    assert cause.causation_id is None
    assert child.causation_id == cause.id

    self_id = uuid.uuid4()
    with pytest.raises(IntegrityError):
        session.execute(
            text(
                """
                INSERT INTO research_events (
                    id, event_type, schema_version, occurred_at, actor_type,
                    subject_type, causation_id, payload
                ) VALUES (
                    :id, 'research.question.created', 1, now(), 'system',
                    'research.question', :id, '{}'::jsonb
                )
                """
            ),
            {"id": self_id},
        )
    session.rollback()
    assert session.get(type(cause), self_id) is None
    assert session.get(type(cause), cause.id) is not None
