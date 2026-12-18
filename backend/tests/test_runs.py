import os
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.application.runs import RunDraft, TransitionDraft, create_run, transition_run
from app.domain.runs import RunStatus, RunWorkflowError
from app.infrastructure.models import (
    ResearchClaim,
    ResearchEvent,
    ResearchEvidence,
    ResearchHypothesis,
    ResearchQuestion,
    ResearchRun,
)


BACKEND_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def isolated_runs(session: Session) -> Iterator[None]:
    session.rollback()
    session.execute(text("DELETE FROM research_run_steps"))
    session.execute(text("DELETE FROM research_runs"))
    session.execute(text("TRUNCATE TABLE research_events"))
    session.commit()
    yield


def _question_id(session: Session) -> uuid.UUID:
    question_id = session.scalar(
        select(ResearchQuestion.id).where(ResearchQuestion.slug == "operational-evidence-criteria")
    )
    assert question_id is not None
    return question_id


def _create(session: Session, **overrides: object) -> ResearchRun:
    values: dict[str, object] = {
        "question_id": _question_id(session),
        "title": "A registered attempt",
        "objective": "Examine one question without treating the run as evidence.",
        "created_by_type": "human",
        "created_by_id": "ada",
        "occurred_at": datetime(2026, 8, 1, 9, 0, tzinfo=UTC),
    }
    values.update(overrides)
    return create_run(session, RunDraft(**values))


def _transition(session: Session, run_id: uuid.UUID, target: RunStatus, **overrides: object) -> ResearchRun:
    hour = {
        RunStatus.PLAN_PROPOSED: 10,
        RunStatus.PLAN_APPROVED: 11,
        RunStatus.RUNNING: 12,
        RunStatus.CRITIQUE: 13,
        RunStatus.SYNTHESIS: 14,
        RunStatus.REVIEW_REQUIRED: 15,
        RunStatus.COMPLETED: 16,
    }.get(target, 17)
    values: dict[str, object] = {
        "run_id": run_id,
        "target": target,
        "actor_type": "human",
        "actor_id": "ada",
        "occurred_at": datetime(2026, 8, 1, hour, 0, tzinfo=UTC),
    }
    values.update(overrides)
    return transition_run(session, TransitionDraft(**values))


def _advance(session: Session, run_id: uuid.UUID, until: RunStatus) -> ResearchRun:
    order = [
        RunStatus.PLAN_PROPOSED,
        RunStatus.PLAN_APPROVED,
        RunStatus.RUNNING,
        RunStatus.CRITIQUE,
        RunStatus.SYNTHESIS,
        RunStatus.REVIEW_REQUIRED,
        RunStatus.COMPLETED,
    ]
    forward = {
        RunStatus.CREATED: RunStatus.PLAN_PROPOSED,
        RunStatus.PLAN_PROPOSED: RunStatus.PLAN_APPROVED,
        RunStatus.PLAN_APPROVED: RunStatus.RUNNING,
        RunStatus.RUNNING: RunStatus.CRITIQUE,
        RunStatus.CRITIQUE: RunStatus.SYNTHESIS,
        RunStatus.SYNTHESIS: RunStatus.REVIEW_REQUIRED,
        RunStatus.REVIEW_REQUIRED: RunStatus.COMPLETED,
    }
    run = session.get(ResearchRun, run_id)
    assert run is not None
    current = run.status
    for target in order:
        if forward.get(current) != target:
            continue
        extras: dict[str, object] = {}
        if target == RunStatus.PLAN_PROPOSED:
            extras["proposed_plan"] = {"approach": "Compare competing accounts."}
        elif target == RunStatus.PLAN_APPROVED:
            extras["approved_plan"] = {"approach": "Compare competing accounts."}
        elif target == RunStatus.COMPLETED:
            extras["result_summary"] = {"note": "Recorded for review."}
            extras["review_decision"] = "inconclusive"
        run = _transition(session, run_id, target, **extras)
        current = target
        if target == until:
            return run
    return run


def _event_count(session: Session) -> int:
    return int(session.scalar(select(func.count()).select_from(ResearchEvent)) or 0)


def test_run_list_is_empty(client):
    response = client.get("/api/v1/runs")

    assert response.status_code == 200
    assert response.json() == {"items": []}


def test_create_run_and_read_it_back(client, session: Session):
    run = _create(session)
    session.commit()

    detail = client.get(f"/api/v1/runs/{run.id}")
    listed = client.get("/api/v1/runs", params={"question_id": str(run.question_id)})
    events = client.get(f"/api/v1/runs/{run.id}/events")

    assert detail.status_code == 200
    body = detail.json()
    assert body["status"] == "created"
    assert body["title"] == "A registered attempt"
    assert body["question"]["slug"] == "operational-evidence-criteria"
    assert body["started_at"] is None
    assert body["completed_at"] is None
    assert body["created_by_id"] == "ada"
    assert [item["id"] for item in listed.json()["items"]] == [str(run.id)]
    assert [item["event_type"] for item in events.json()["items"]] == ["research.run.created"]
    assert events.json()["items"][0]["causation_id"] is None
    assert events.json()["items"][0]["subject_type"] == "research_run"


def test_unknown_run_returns_404(client):
    missing = uuid.uuid4()

    assert client.get(f"/api/v1/runs/{missing}").status_code == 404
    assert client.get(f"/api/v1/runs/{missing}/events").status_code == 404
    assert client.get(f"/api/v1/questions/{uuid.uuid4()}/runs").status_code == 404


def test_run_filters_and_pagination(client, session: Session):
    first = _create(session, title="First attempt")
    session.commit()
    second = _create(session, title="Second attempt")
    session.commit()
    _advance(session, second.id, RunStatus.RUNNING)
    session.commit()
    third = _create(session, title="Third attempt")
    session.commit()

    page = client.get("/api/v1/runs", params={"limit": 2, "offset": 0})
    rest = client.get("/api/v1/runs", params={"limit": 2, "offset": 2})
    running = client.get("/api/v1/runs", params={"status": "running"})
    by_question = client.get(f"/api/v1/questions/{first.question_id}/runs")
    other_question = client.get("/api/v1/runs", params={"question_id": str(uuid.uuid4())})

    assert [item["id"] for item in page.json()["items"]] == [str(first.id), str(second.id)]
    assert [item["id"] for item in rest.json()["items"]] == [str(third.id)]
    assert [item["id"] for item in running.json()["items"]] == [str(second.id)]
    assert len(by_question.json()["items"]) == 3
    assert other_question.json() == {"items": []}


def test_valid_transition_sequence_records_events_and_timestamps(session: Session):
    run = _create(session)
    session.commit()
    created = session.scalars(
        select(ResearchEvent).where(ResearchEvent.subject_id == run.id)
    ).one()
    proposed = _transition(
        session,
        run.id,
        RunStatus.PLAN_PROPOSED,
        proposed_plan={"approach": "Compare competing accounts."},
        causation_id=created.id,
    )
    session.commit()
    assert proposed.status == RunStatus.PLAN_PROPOSED
    finished = _advance(session, run.id, RunStatus.COMPLETED)
    session.commit()

    assert finished.status == RunStatus.COMPLETED
    assert finished.started_at == datetime(2026, 8, 1, 12, 0, tzinfo=UTC)
    assert finished.completed_at == datetime(2026, 8, 1, 16, 0, tzinfo=UTC)
    assert finished.approved_plan == {"approach": "Compare competing accounts."}
    assert finished.result_summary == {
        "note": "Recorded for review.",
        "review_decision": "inconclusive",
    }
    events = session.scalars(
        select(ResearchEvent)
        .where(ResearchEvent.subject_id == run.id)
        .order_by(ResearchEvent.occurred_at)
    ).all()
    assert [event.event_type for event in events] == [
        "research.run.created",
        "research.run.plan_proposed",
        "research.run.plan_approved",
        "research.run.started",
        "research.run.critique_started",
        "research.run.synthesis_started",
        "research.run.review_required",
        "research.run.completed",
    ]
    assert events[1].causation_id == created.id
    assert events[0].causation_id is None
    completed = events[-1]
    assert completed.payload == {
        "from_status": "review_required",
        "to_status": "completed",
        "review_decision": "inconclusive",
        "reviewer_id": "ada",
    }
    assert completed.actor_type.value == "human"
    assert completed.actor_id == "ada"
    assert "approach" not in completed.payload
    assert "note" not in completed.payload


def test_invalid_transition_does_not_append_an_event(session: Session):
    run = _create(session)
    session.commit()
    before = _event_count(session)

    with pytest.raises(RunWorkflowError, match="cannot transition"):
        _transition(session, run.id, RunStatus.RUNNING)
    session.rollback()

    stored = session.get(ResearchRun, run.id)
    assert stored is not None
    assert stored.status == RunStatus.CREATED
    assert _event_count(session) == before


def test_missing_plan_and_result_are_rejected(session: Session):
    run = _create(session)
    _transition(
        session,
        run.id,
        RunStatus.PLAN_PROPOSED,
        proposed_plan={"approach": "Compare competing accounts."},
    )
    session.commit()

    with pytest.raises(RunWorkflowError, match="approved plan"):
        _transition(session, run.id, RunStatus.PLAN_APPROVED, approved_plan={})
    session.rollback()
    assert session.get(ResearchRun, run.id).status == RunStatus.PLAN_PROPOSED

    _advance(session, run.id, RunStatus.REVIEW_REQUIRED)
    session.commit()
    with pytest.raises(RunWorkflowError, match="result summary"):
        _transition(session, run.id, RunStatus.COMPLETED, review_decision="rejected")
    session.rollback()
    with pytest.raises(RunWorkflowError, match="approved, rejected, or inconclusive"):
        _transition(
            session,
            run.id,
            RunStatus.COMPLETED,
            result_summary={"note": "Recorded for review."},
            review_decision="recorded",
        )
    session.rollback()
    assert session.get(ResearchRun, run.id).status == RunStatus.REVIEW_REQUIRED
    assert session.get(ResearchRun, run.id).result_summary is None


def test_completion_records_a_closed_human_decision(session: Session):
    run = _create(session)
    _advance(session, run.id, RunStatus.REVIEW_REQUIRED)
    session.commit()
    hypotheses = session.scalar(select(func.count()).select_from(ResearchHypothesis))
    claims = session.scalar(select(func.count()).select_from(ResearchClaim))
    evidence = session.scalar(select(func.count()).select_from(ResearchEvidence))

    with pytest.raises(RunWorkflowError, match="human reviewer"):
        _transition(
            session,
            run.id,
            RunStatus.COMPLETED,
            actor_type="agent",
            actor_id="scribe",
            review_decision="approved",
            result_summary={"note": "An agent cannot close the review."},
        )
    session.rollback()
    with pytest.raises(RunWorkflowError, match="reviewer id"):
        _transition(
            session,
            run.id,
            RunStatus.COMPLETED,
            actor_id=None,
            review_decision="approved",
            result_summary={"note": "A person must be named."},
        )
    session.rollback()
    with pytest.raises(RunWorkflowError, match="approved, rejected, or inconclusive"):
        _transition(
            session,
            run.id,
            RunStatus.COMPLETED,
            review_decision="needs_revision",
            result_summary={"note": "There is no revision route."},
        )
    session.rollback()
    with pytest.raises(RunWorkflowError, match="conflicts"):
        _transition(
            session,
            run.id,
            RunStatus.COMPLETED,
            review_decision="approved",
            result_summary={"note": "The summary disagrees.", "review_decision": "rejected"},
        )
    session.rollback()
    assert session.get(ResearchRun, run.id).status == RunStatus.REVIEW_REQUIRED

    finished = _transition(
        session,
        run.id,
        RunStatus.COMPLETED,
        review_decision="rejected",
        result_summary={"note": "The reported requirements were not met."},
    )
    session.commit()

    assert finished.status == RunStatus.COMPLETED
    assert finished.result_summary["review_decision"] == "rejected"
    assert session.scalar(select(func.count()).select_from(ResearchHypothesis)) == hypotheses
    assert session.scalar(select(func.count()).select_from(ResearchClaim)) == claims
    assert session.scalar(select(func.count()).select_from(ResearchEvidence)) == evidence


def test_flushed_transition_rolls_back_with_its_event(migrated_database: str, session: Session):
    run = _create(session)
    session.commit()
    engine = create_engine(migrated_database, pool_pre_ping=True)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    worker = factory()
    try:
        moved = _transition(
            worker,
            run.id,
            RunStatus.PLAN_PROPOSED,
            proposed_plan={"approach": "Compare competing accounts."},
        )
        assert moved.status == RunStatus.PLAN_PROPOSED
        flushed = worker.scalar(
            select(ResearchEvent).where(
                ResearchEvent.subject_id == run.id,
                ResearchEvent.event_type == "research.run.plan_proposed",
            )
        )
        assert flushed is not None
        worker.rollback()
    finally:
        worker.close()

    checker = factory()
    try:
        stored = checker.get(ResearchRun, run.id)
        assert stored is not None
        assert stored.status == RunStatus.CREATED
        assert stored.proposed_plan is None
        remaining = checker.scalar(
            select(func.count())
            .select_from(ResearchEvent)
            .where(
                ResearchEvent.subject_id == run.id,
                ResearchEvent.event_type == "research.run.plan_proposed",
            )
        )
        assert remaining == 0
    finally:
        checker.close()
        engine.dispose()


def test_terminal_run_cannot_transition(session: Session):
    run = _create(session)
    _advance(session, run.id, RunStatus.COMPLETED)
    session.commit()
    before = _event_count(session)

    with pytest.raises(RunWorkflowError, match="cannot transition further"):
        _transition(
            session,
            run.id,
            RunStatus.CANCELLED,
            failure_reason="The run was already complete.",
        )
    session.rollback()

    stored = session.get(ResearchRun, run.id)
    assert stored is not None
    assert stored.status == RunStatus.COMPLETED
    assert _event_count(session) == before


def test_cancel_and_budget_exhaustion(session: Session):
    cancelled = _create(session, title="Stopped before work")
    _transition(
        session,
        cancelled.id,
        RunStatus.CANCELLED,
        failure_reason="The attempt was withdrawn.",
        occurred_at=datetime(2026, 8, 1, 18, 0, tzinfo=UTC),
    )
    session.commit()
    stored = session.get(ResearchRun, cancelled.id)
    assert stored is not None
    assert stored.status == RunStatus.CANCELLED
    assert stored.started_at is None
    assert stored.completed_at == datetime(2026, 8, 1, 18, 0, tzinfo=UTC)

    exhausted = _create(session, title="Stopped for the budget")
    _advance(session, exhausted.id, RunStatus.RUNNING)
    _transition(
        session,
        exhausted.id,
        RunStatus.BUDGET_EXHAUSTED,
        failure_reason="The allotted budget was reached.",
        occurred_at=datetime(2026, 8, 1, 19, 0, tzinfo=UTC),
    )
    session.commit()
    stored = session.get(ResearchRun, exhausted.id)
    assert stored is not None
    assert stored.status == RunStatus.BUDGET_EXHAUSTED
    assert stored.started_at == datetime(2026, 8, 1, 12, 0, tzinfo=UTC)
    assert stored.completed_at == datetime(2026, 8, 1, 19, 0, tzinfo=UTC)


def test_failed_transition_rolls_back_the_run_and_the_event(session: Session):
    run = _create(session)
    session.rollback()

    assert session.scalar(select(func.count()).select_from(ResearchRun)) == 0
    assert _event_count(session) == 0

    run = _create(session)
    session.commit()
    before = _event_count(session)
    with pytest.raises(RunWorkflowError, match="causation reference"):
        _transition(
            session,
            run.id,
            RunStatus.PLAN_PROPOSED,
            proposed_plan={"approach": "Compare competing accounts."},
            causation_id=uuid.uuid4(),
        )
    session.rollback()
    assert session.get(ResearchRun, run.id).status == RunStatus.CREATED
    assert session.get(ResearchRun, run.id).proposed_plan is None
    assert _event_count(session) == before


def test_restricted_plan_keys_are_rejected(session: Session):
    run = _create(session)
    session.commit()

    with pytest.raises(RunWorkflowError, match="restricted"):
        _transition(
            session,
            run.id,
            RunStatus.PLAN_PROPOSED,
            proposed_plan={"x-api-key": "not-stored"},
        )
    session.rollback()
    assert session.get(ResearchRun, run.id).status == RunStatus.CREATED


def test_concurrent_transition_fails_cleanly(migrated_database: str, session: Session):
    run = _create(session)
    session.commit()
    engine = create_engine(migrated_database, pool_pre_ping=True)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    holder = factory()
    waiter = factory()
    try:
        holder.scalar(
            select(ResearchRun).where(ResearchRun.id == run.id).with_for_update()
        )
        waiter.execute(text("SET lock_timeout = '300ms'"))
        with pytest.raises(OperationalError):
            _transition(
                waiter,
                run.id,
                RunStatus.PLAN_PROPOSED,
                proposed_plan={"approach": "Compare competing accounts."},
            )
        waiter.rollback()
        _transition(
            holder,
            run.id,
            RunStatus.PLAN_PROPOSED,
            proposed_plan={"approach": "Compare competing accounts."},
        )
        holder.commit()
    finally:
        waiter.close()
        holder.close()
        engine.dispose()

    later_engine = create_engine(migrated_database, pool_pre_ping=True)
    later = sessionmaker(bind=later_engine, expire_on_commit=False)()
    try:
        with pytest.raises(RunWorkflowError, match="cannot transition"):
            _transition(
                later,
                run.id,
                RunStatus.PLAN_PROPOSED,
                proposed_plan={"approach": "A second proposal."},
            )
        later.rollback()
        stored = later.get(ResearchRun, run.id)
        assert stored is not None
        assert stored.status == RunStatus.PLAN_PROPOSED
        assert stored.proposed_plan == {"approach": "Compare competing accounts."}
        event_types = later.scalars(
            select(ResearchEvent.event_type).where(ResearchEvent.subject_id == run.id)
        ).all()
        assert event_types.count("research.run.plan_proposed") == 1
    finally:
        later.close()
        later_engine.dispose()


def test_run_mutation_routes_are_not_exposed(client):
    missing = uuid.uuid4()

    assert client.post("/api/v1/runs", json={}).status_code == 405
    assert client.patch(f"/api/v1/runs/{missing}", json={}).status_code == 405
    assert client.delete(f"/api/v1/runs/{missing}").status_code == 405


def test_runs_migration_downgrade_and_upgrade(migrated_database: str, session: Session):
    session.close()
    os.environ["ALEMBIC_DATABASE_URL"] = migrated_database
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    engine = create_engine(migrated_database)
    try:
        with engine.connect() as connection:
            programmes = connection.scalar(text("SELECT count(*) FROM research_programmes"))
            assert connection.scalar(text("SELECT to_regclass('research_runs')")) is not None
        command.downgrade(config, "0006_event_causation_not_self")
        with engine.connect() as connection:
            assert connection.scalar(text("SELECT to_regclass('research_runs')")) is None
            assert connection.scalar(text("SELECT count(*) FROM research_programmes")) == programmes
            assert connection.scalar(text("SELECT to_regclass('research_events')")) is not None
    finally:
        command.upgrade(config, "head")
        with engine.connect() as connection:
            assert connection.scalar(text("SELECT to_regclass('research_runs')")) is not None
            assert connection.scalar(text("SELECT count(*) FROM research_runs")) == 0
        engine.dispose()


def test_registry_events_and_health_remain_available(client):
    assert client.get("/api/v1/programmes").status_code == 200
    assert client.get("/api/v1/questions").status_code == 200
    assert client.get("/api/v1/events").status_code == 200
    assert client.get("/api/v1/events/count").json() == {"count": 0}
    assert client.get("/health").json()["status"] == "ok"
    ready = client.get("/ready")
    assert ready.status_code == 200
    assert ready.json()["database"] == "connected"
