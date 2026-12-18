import threading
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.orm import Session, sessionmaker

from app.application.agents import AgentStatusChange, change_agent_status
from app.demonstration.__main__ import main
from app.demonstration.scenario import (
    CRITIC_COUNTERARGUMENT,
    ROLE_RESULTS,
    SCENARIO_ID,
    SCENARIO_VERSION,
)
from app.demonstration.service import (
    DemonstrationError,
    approve_demonstration,
    execute_demonstration,
    prepare_demonstration,
    review_demonstration,
)
from app.domain.agents import AgentStatus
from app.domain.runtime import agent_result_schema
from app.domain.runs import RunStatus
from app.infrastructure.models import (
    Agent,
    ResearchClaim,
    ResearchEvent,
    ResearchEvidence,
    ResearchHypothesis,
    ResearchRun,
    ResearchRunStep,
)
from app.providers.contract import STRUCTURED_OUTPUT, ProviderRequest
from app.providers.mock import MockProvider


WHEN = datetime(2026, 8, 5, 9, 0, tzinfo=UTC)
LATER = datetime(2026, 8, 5, 12, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def isolated_demonstration(session: Session) -> Iterator[None]:
    session.rollback()
    session.execute(text("DELETE FROM research_run_steps"))
    session.execute(text("DELETE FROM research_runs"))
    session.execute(text("DELETE FROM agent_role_assignments"))
    session.execute(text("DELETE FROM agent_model_profiles"))
    session.execute(text("DELETE FROM agents"))
    session.execute(text("TRUNCATE TABLE research_events"))
    session.commit()
    yield


def test_cli_requires_a_person_before_approval():
    with pytest.raises(SystemExit) as caught:
        main(["approve"])
    assert caught.value.code == 2


def test_prepare_is_idempotent_and_does_not_approve(session: Session):
    run = prepare_demonstration(session, actor_id="ada", occurred_at=WHEN)
    assert run.status == RunStatus.PLAN_PROPOSED
    assert run.correlation_id == SCENARIO_ID
    agents = session.scalars(select(Agent).where(Agent.slug.like("sentience-%"))).all()
    assert len(agents) == 4
    assert {agent.status for agent in agents} == {AgentStatus.ACTIVE}
    events = _count_events(session)
    again = prepare_demonstration(session, actor_id="ada", occurred_at=LATER)
    assert again.id == run.id
    assert again.status == RunStatus.PLAN_PROPOSED
    assert session.scalar(select(func.count()).select_from(Agent).where(Agent.slug.like("sentience-%"))) == 4
    assert _count_events(session) == events
    with pytest.raises(DemonstrationError, match="approved plan"):
        execute_demonstration(session)


def test_cycle_uses_the_runtime_and_keeps_the_disagreement(session: Session, client):
    hypotheses = _count(session, ResearchHypothesis)
    claims = _count(session, ResearchClaim)
    evidence = _count(session, ResearchEvidence)
    prepare_demonstration(session, actor_id="ada", occurred_at=WHEN)
    with pytest.raises(DemonstrationError, match="after the runtime"):
        review_demonstration(
            session,
            actor_id="ada",
            decision="inconclusive",
            occurred_at=LATER,
        )
    approved = approve_demonstration(session, actor_id="ada", occurred_at=WHEN)
    assert approved.status == RunStatus.PLAN_APPROVED
    assert approved.approved_plan == approved.proposed_plan
    approval_events = _count_events(session, "research.run.plan_approved")
    approve_demonstration(session, actor_id="ada", occurred_at=LATER)
    assert _count_events(session, "research.run.plan_approved") == approval_events

    finished = execute_demonstration(session)
    assert finished.status == RunStatus.REVIEW_REQUIRED
    steps = session.scalars(
        select(ResearchRunStep).where(ResearchRunStep.run_id == finished.id).order_by(ResearchRunStep.sequence)
    ).all()
    assert [step.role_key for step in steps] == ["explorer", "analyst", "critic", "synthesizer"]
    assert [step.status for step in steps] == ["succeeded", "succeeded", "succeeded", "succeeded"]
    summaries = [step.output_payload["summary"] for step in steps]
    assert len(set(summaries)) == 4
    for step in steps:
        assert step.output_payload["simulation"] is True
        assert step.output_payload["source_references"] == []
        assert step.output_payload == ROLE_RESULTS[step.role_key]
        assert step.execution_metadata["scenario_id"] == str(SCENARIO_ID)
        assert step.execution_metadata["scenario_version"] == SCENARIO_VERSION
        assert step.execution_metadata["provider_type"] == "mock"
    critic = next(step for step in steps if step.role_key == "critic")
    assert critic.output_payload["counterarguments"] == [CRITIC_COUNTERARGUMENT]
    assert finished.result_summary["counterarguments"] == [
        {"step_id": str(critic.id), "text": CRITIC_COUNTERARGUMENT}
    ]
    assert finished.result_summary["disagreement_preserved"] is True
    assert _count(session, ResearchHypothesis) == hypotheses
    assert _count(session, ResearchClaim) == claims
    assert _count(session, ResearchEvidence) == evidence
    events_after_execute = _count_events(session)
    with pytest.raises(DemonstrationError, match="does not run again"):
        execute_demonstration(session)
    assert _count_events(session) == events_after_execute

    reviewed = review_demonstration(
        session,
        actor_id="reviewer-ada",
        decision="inconclusive",
        occurred_at=LATER,
    )
    assert reviewed.status == RunStatus.COMPLETED
    assert reviewed.result_summary["review_decision"] == "inconclusive"
    completed = _count_events(session, "research.run.completed")
    review_demonstration(
        session,
        actor_id="reviewer-ada",
        decision="inconclusive",
        occurred_at=LATER,
    )
    assert _count_events(session, "research.run.completed") == completed
    with pytest.raises(DemonstrationError, match="different human review"):
        review_demonstration(
            session,
            actor_id="reviewer-ada",
            decision="approved",
            occurred_at=LATER,
        )

    body = client.get("/api/v1/demonstration")
    assert body.status_code == 200
    payload = body.json()
    assert payload["question_slug"] == "operational-evidence-criteria"
    assert payload["programme_title"] == "PROJECT SENTIENCE"
    assert payload["run"]["status"] == "completed"
    assert payload["run"]["review_decision"] == "inconclusive"
    assert [item["title"] for item in payload["positions"]] == [
        "Functional Evidence",
        "Epistemic Underdetermination",
    ]
    assert [item["role_key"] for item in payload["participants"]] == [
        "explorer",
        "analyst",
        "critic",
        "synthesizer",
    ]
    assert payload["notices"]
    assert "MockProvider" in payload["notices"][0]
    assert client.post("/api/v1/demonstration").status_code == 405
    listed = client.get(f"/api/v1/runs/{finished.id}/steps")
    assert listed.status_code == 200
    assert len(listed.json()["items"]) == 4


def test_unprepared_demonstration_is_only_the_registered_question(session: Session, client):
    body = client.get("/api/v1/demonstration")
    assert body.status_code == 200
    payload = body.json()
    assert payload["run"] is None
    assert payload["positions"] == []
    assert payload["question_title"].startswith("What evidence could justify")
    assert all(item["agent_id"] is None for item in payload["participants"])
    with pytest.raises(DemonstrationError, match="not been prepared"):
        approve_demonstration(session, actor_id="ada", occurred_at=WHEN)


def _snapshot_results(session: Session, run_id: uuid.UUID) -> dict:
    run = session.get(ResearchRun, run_id)
    steps = session.scalars(
        select(ResearchRunStep).where(ResearchRunStep.run_id == run_id).order_by(ResearchRunStep.sequence)
    ).all()
    return {
        "approved_plan": run.approved_plan,
        "result_summary": {
            key: value for key, value in run.result_summary.items() if key != "review_decision"
        },
        "steps": [
            {
                "id": step.id,
                "agent_id": step.agent_id,
                "role_version": step.role_version,
                "model_profile_id": step.model_profile_id,
                "model_profile_version": step.model_profile_version,
                "provider_key": step.provider_key,
                "model_key": step.model_key,
                "output_payload": step.output_payload,
                "execution_metadata": step.execution_metadata,
            }
            for step in steps
        ],
    }


def test_retry_after_a_finished_runtime_does_not_duplicate_the_run(session: Session):
    prepare_demonstration(session, actor_id="ada", occurred_at=WHEN)
    approve_demonstration(session, actor_id="ada", occurred_at=WHEN)
    finished = execute_demonstration(session)
    events = _count_events(session)
    with pytest.raises(DemonstrationError, match="does not run again"):
        execute_demonstration(session)
    session.expire_all()
    assert session.scalar(select(func.count()).select_from(ResearchRun)) == 1
    assert session.get(ResearchRun, finished.id).status == RunStatus.REVIEW_REQUIRED
    assert session.scalar(
        select(func.count()).select_from(ResearchRunStep).where(ResearchRunStep.run_id == finished.id)
    ) == 4
    assert _count_events(session) == events
    assert _count_events(session, "research.run.execution_started") == 1


def test_completed_results_stay_unchanged(session: Session):
    prepare_demonstration(session, actor_id="ada", occurred_at=WHEN)
    approve_demonstration(session, actor_id="ada", occurred_at=WHEN)
    finished = execute_demonstration(session)
    before = _snapshot_results(session, finished.id)
    critic = next(step for step in before["steps"] if step["output_payload"]["counterarguments"])
    assert before["result_summary"]["counterarguments"] == [
        {"step_id": str(critic["id"]), "text": CRITIC_COUNTERARGUMENT}
    ]
    review_demonstration(
        session,
        actor_id="reviewer-ada",
        decision="inconclusive",
        occurred_at=LATER,
    )
    prepare_demonstration(session, actor_id="ada", occurred_at=LATER)
    approve_demonstration(session, actor_id="ada", occurred_at=LATER)
    with pytest.raises(DemonstrationError, match="does not run again"):
        execute_demonstration(session)
    review_demonstration(
        session,
        actor_id="reviewer-ada",
        decision="inconclusive",
        occurred_at=LATER,
    )
    session.expire_all()
    after = _snapshot_results(session, finished.id)
    assert after == before
    assert session.get(ResearchRun, finished.id).result_summary["review_decision"] == "inconclusive"
    assert session.scalar(select(func.count()).select_from(ResearchRun)) == 1


def test_concurrent_reviews_accept_only_one_decision(migrated_database: str, session: Session):
    prepare_demonstration(session, actor_id="ada", occurred_at=WHEN)
    approve_demonstration(session, actor_id="ada", occurred_at=WHEN)
    finished = execute_demonstration(session)
    before = _snapshot_results(session, finished.id)
    engine = create_engine(migrated_database, pool_pre_ping=True)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    outcomes: dict[str, object] = {}
    barrier = threading.Barrier(2)

    def review_one(name: str, decision: str) -> None:
        db = factory()
        try:
            barrier.wait(5)
            review_demonstration(
                db,
                actor_id=name,
                decision=decision,
                occurred_at=LATER,
            )
            outcomes[name] = "accepted"
        except DemonstrationError as exc:
            outcomes[name] = str(exc)
            db.rollback()
        finally:
            db.close()

    threads = (
        threading.Thread(target=review_one, args=("reviewer-one", "approved")),
        threading.Thread(target=review_one, args=("reviewer-two", "rejected")),
    )
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(20)
    engine.dispose()
    assert sorted(outcomes.values()) == [
        "This demonstration already has a different human review",
        "accepted",
    ]
    session.expire_all()
    stored = session.get(ResearchRun, finished.id)
    assert stored.status == RunStatus.COMPLETED
    assert stored.result_summary["review_decision"] in {"approved", "rejected"}
    assert _count_events(session, "research.run.completed") == 1
    assert _snapshot_results(session, finished.id) == before


def test_disabled_participant_is_not_silently_reactivated(session: Session):
    prepare_demonstration(session, actor_id="ada", occurred_at=WHEN)
    explorer = session.scalar(select(Agent).where(Agent.slug == "sentience-explorer"))
    change_agent_status(
        session,
        AgentStatusChange(
            agent_id=explorer.id,
            status=AgentStatus.DISABLED,
            occurred_at=WHEN,
            actor_type="human",
            actor_id="ada",
        ),
    )
    session.commit()
    with pytest.raises(DemonstrationError, match="not reactivated"):
        prepare_demonstration(session, actor_id="ada", occurred_at=LATER)
    session.rollback()
    assert session.scalar(select(func.count()).select_from(ResearchRun)) == 1


@pytest.mark.parametrize("role_key", ["explorer", "analyst", "critic", "synthesizer"])
def test_scenario_fixture_is_deterministic_and_role_specific(role_key: str):
    provider = MockProvider()
    first = _complete(provider, role_key)
    second = _complete(provider, role_key)
    assert first.structured_output == second.structured_output
    assert first.structured_output == ROLE_RESULTS[role_key]
    assert first.execution_metadata["scenario_version"] == SCENARIO_VERSION
    assert first.execution_metadata["deterministic"] is True
    other = "analyst" if role_key == "explorer" else "explorer"
    assert first.structured_output["summary"] != ROLE_RESULTS[other]["summary"]
    from app.providers.schema import matches_schema

    assert matches_schema(first.structured_output, agent_result_schema(role_key))


def _complete(provider: MockProvider, role_key: str):
    import asyncio

    user_input = (
        '{"input":{"scenario_id":"%s","scenario_version":%s},"task":"%s"}'
        % (SCENARIO_ID, SCENARIO_VERSION, role_key)
    )
    request = ProviderRequest(
        request_id=uuid.uuid4(),
        agent_id=uuid.uuid4(),
        role_key=role_key,
        model_profile_id=uuid.uuid4(),
        model_profile_version=1,
        provider_key="mock",
        model_key="mock-sim-1",
        system_instruction="Simulated research role.",
        user_input=user_input,
        structured_output_schema=agent_result_schema(role_key),
        requested_capabilities=frozenset({STRUCTURED_OUTPUT}),
    )
    return asyncio.run(provider.complete(request))


def _count_events(session: Session, event_type: str | None = None) -> int:
    statement = select(func.count()).select_from(ResearchEvent)
    if event_type is not None:
        statement = statement.where(ResearchEvent.event_type == event_type)
    return int(session.scalar(statement) or 0)


def _count(session: Session, model) -> int:
    return int(session.scalar(select(func.count()).select_from(model)) or 0)
