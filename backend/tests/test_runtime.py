import asyncio
import copy
import threading
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy import create_engine, func, null, select, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.application.agents import (
    AgentDraft,
    AgentStatusChange,
    AssignmentDraft,
    RevocationDraft,
    register_agent,
    assign_role,
    change_agent_status,
    revoke_assignment,
)
from app.application.model_profiles import (
    ProfileDraft,
    ProfileStatusChange,
    create_model_profile,
    change_model_profile_status,
)
from app.application import runtime as runtime_module
from app.application.runtime import ExecutionRequest, execute_run, recover_interrupted_runs
from app.application.runs import RunDraft, TransitionDraft, create_run, transition_run
from app.domain.agents import AgentStatus, default_role_id
from app.domain.model_profiles import ProfileStatus
from app.domain.runtime import RuntimeExecutionError
from app.domain.runs import RunStatus
from app.infrastructure.models import (
    Agent,
    AgentRoleAssignment,
    ResearchClaim,
    ResearchEvent,
    ResearchEvidence,
    ResearchHypothesis,
    ResearchQuestion,
    ResearchRun,
    ResearchRunStep,
)


WHEN = datetime(2026, 8, 4, 9, 0, tzinfo=UTC)
ROLES = ("explorer", "analyst", "critic", "synthesizer")


@pytest.fixture(autouse=True)
def isolated_runtime(session: Session) -> Iterator[None]:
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


def _agent(session: Session, slug: str, name: str):
    agent = register_agent(
        session,
        AgentDraft(
            slug=slug,
            display_name=name,
            agent_type="internal",
            description="A laboratory participant.",
            occurred_at=WHEN,
            actor_type="human",
            actor_id="runtime-clerk",
        ),
    )
    change_agent_status(
        session,
        AgentStatusChange(
            agent_id=agent.id,
            status=AgentStatus.ACTIVE,
            occurred_at=WHEN,
            actor_type="human",
            actor_id="runtime-clerk",
        ),
    )
    return agent


def _profile(session: Session, agent_id: uuid.UUID):
    profile = create_model_profile(
        session,
        ProfileDraft(
            agent_id=agent_id,
            profile_key="default",
            provider_key="mock",
            model_key="mock-sim-1",
            display_name="Simulation profile",
            occurred_at=WHEN,
            actor_type="human",
            actor_id="runtime-clerk",
            configuration={"temperature": 0},
        ),
    )
    return change_model_profile_status(
        session,
        ProfileStatusChange(
            profile_id=profile.id,
            status=ProfileStatus.ACTIVE,
            occurred_at=WHEN,
            actor_type="human",
            actor_id="runtime-clerk",
        ),
    )


def _laboratory(session: Session, *, suffix: str = "one", critic_fault: str | None = None):
    holders = []
    for role in ROLES:
        agent = _agent(session, f"{role}-{suffix}", role.title())
        assignment = assign_role(
            session,
            AssignmentDraft(
                agent_id=agent.id,
                role_id=default_role_id(role),
                occurred_at=WHEN,
                actor_type="human",
                actor_id="runtime-clerk",
            ),
        )
        profile = _profile(session, agent.id)
        holders.append((role, agent, assignment, profile))
    run = create_run(
        session,
        RunDraft(
            question_id=_question_id(session),
            title="A simulated cycle",
            objective="Exercise the runtime without treating the output as evidence.",
            created_by_type="human",
            created_by_id="ada",
            occurred_at=WHEN,
        ),
    )
    steps = []
    for index, (role, agent, _assignment, profile) in enumerate(holders, start=1):
        research_input: dict = {"material": f"{role} task material"}
        if role == "critic" and critic_fault is not None:
            research_input["simulation_control"] = {"simulation_fault": critic_fault}
        steps.append(
            {
                "sequence": index,
                "role_key": role,
                "agent_id": str(agent.id),
                "role_id": str(default_role_id(role)),
                "model_profile_id": str(profile.id),
                "model_profile_version": profile.version,
                "task": f"Perform the {role} task.",
                "input": research_input,
            }
        )
    plan = {
        "schema_version": 1,
        "objective": "Exercise the runtime without treating the output as evidence.",
        "scope": "One simulated pass over a single question.",
        "constraints": "Do not invent sources or convert output into claims.",
        "steps": steps,
    }
    transition_run(
        session,
        TransitionDraft(
            run_id=run.id,
            target=RunStatus.PLAN_PROPOSED,
            actor_type="human",
            actor_id="ada",
            occurred_at=WHEN,
            proposed_plan={"schema_version": 1, "note": "Proposal only."},
        ),
    )
    transition_run(
        session,
        TransitionDraft(
            run_id=run.id,
            target=RunStatus.PLAN_APPROVED,
            actor_type="human",
            actor_id="ada",
            occurred_at=WHEN,
            approved_plan=plan,
        ),
    )
    session.commit()
    return run


def test_runtime_reaches_review_and_preserves_disagreement(client, session: Session):
    claims = session.scalar(select(func.count()).select_from(ResearchClaim))
    hypotheses = session.scalar(select(func.count()).select_from(ResearchHypothesis))
    evidence = session.scalar(select(func.count()).select_from(ResearchEvidence))
    run = _laboratory(session)
    finished = asyncio.run(execute_run(session, ExecutionRequest(run_id=run.id)))
    assert finished.status == RunStatus.REVIEW_REQUIRED
    steps = session.scalars(
        select(ResearchRunStep).where(ResearchRunStep.run_id == run.id).order_by(ResearchRunStep.sequence)
    ).all()
    assert [step.role_key for step in steps] == list(ROLES)
    assert all(step.status == "succeeded" for step in steps)
    assert all(step.output_payload["simulation"] is True for step in steps)
    assert all(step.output_payload["source_references"] == [] for step in steps)
    assert all(step.execution_metadata["provider_type"] == "mock" for step in steps)
    assert all(step.execution_metadata["deterministic"] is True for step in steps)
    critic = next(step for step in steps if step.role_key == "critic")
    assert critic.input_payload["prior_steps"][0]["role_key"] == "explorer"
    assert critic.input_payload["prior_steps"][1]["role_key"] == "analyst"
    summary = finished.result_summary
    assert summary["simulation"] is True
    assert summary["source_references"] == []
    assert summary["disagreement_preserved"] is True
    assert summary["counterarguments"] == [
        {"step_id": str(critic.id), "text": text}
        for text in critic.output_payload["counterarguments"]
    ]
    event_types = session.scalars(select(ResearchEvent.event_type)).all()
    for required in (
        "research.run.execution_started",
        "research.run.step_created",
        "research.run.step_started",
        "research.run.step_completed",
        "research.run.execution_completed",
        "research.run.review_required",
    ):
        assert required in event_types
    assert "system_instruction" not in str(session.scalars(select(ResearchEvent.payload)).all())
    assert session.scalar(select(func.count()).select_from(ResearchClaim)) == claims
    assert session.scalar(select(func.count()).select_from(ResearchHypothesis)) == hypotheses
    assert session.scalar(select(func.count()).select_from(ResearchEvidence)) == evidence
    reviewed = transition_run(
        session,
        TransitionDraft(
            run_id=run.id,
            target=RunStatus.COMPLETED,
            actor_type="human",
            actor_id="reviewer-ada",
            occurred_at=datetime(2026, 8, 4, 12, 0, tzinfo=UTC),
            review_decision="inconclusive",
            result_summary=finished.result_summary,
        ),
    )
    session.commit()
    assert reviewed.status == RunStatus.COMPLETED
    assert reviewed.result_summary["review_decision"] == "inconclusive"
    listed = client.get(f"/api/v1/runs/{run.id}/steps")
    assert listed.status_code == 200
    assert [item["role_key"] for item in listed.json()["items"]] == list(ROLES)
    detail = client.get(f"/api/v1/steps/{steps[0].id}")
    assert detail.status_code == 200
    assert detail.json()["execution_metadata"]["execution_mode"] == "simulation"
    assert client.post(f"/api/v1/runs/{run.id}/execute", json={}).status_code == 404


def test_runtime_rejects_a_run_without_an_approved_execution_plan(session: Session):
    run = create_run(
        session,
        RunDraft(
            question_id=_question_id(session),
            title="Unready",
            objective="Stay at the start.",
            created_by_type="human",
            created_by_id="ada",
            occurred_at=WHEN,
        ),
    )
    session.commit()
    with pytest.raises(RuntimeExecutionError, match="not awaiting execution"):
        asyncio.run(execute_run(session, ExecutionRequest(run_id=run.id)))
    assert session.get(ResearchRun, run.id).status == RunStatus.CREATED


def test_runtime_stops_after_a_provider_failure_and_keeps_earlier_steps(session: Session):
    run = _laboratory(session, critic_fault="timeout")
    with pytest.raises(RuntimeExecutionError, match="stopped"):
        asyncio.run(execute_run(session, ExecutionRequest(run_id=run.id)))
    session.expire_all()
    stored = session.get(ResearchRun, run.id)
    assert stored.status == RunStatus.FAILED
    steps = session.scalars(
        select(ResearchRunStep).where(ResearchRunStep.run_id == run.id).order_by(ResearchRunStep.sequence)
    ).all()
    assert [step.status for step in steps] == ["succeeded", "succeeded", "failed"]
    assert steps[2].error_code == "timeout"
    assert session.scalar(
        select(func.count()).select_from(ResearchRunStep).where(ResearchRunStep.role_key == "synthesizer")
    ) == 0


def test_runtime_rejects_a_second_execution(session: Session):
    run = _laboratory(session)
    asyncio.run(execute_run(session, ExecutionRequest(run_id=run.id)))
    events = session.scalar(select(func.count()).select_from(ResearchEvent))
    with pytest.raises(RuntimeExecutionError, match="not awaiting execution"):
        asyncio.run(execute_run(session, ExecutionRequest(run_id=run.id)))
    assert session.scalar(select(func.count()).select_from(ResearchEvent)) == events


def test_invalid_result_fails_the_step(session: Session):
    run = _laboratory(session)

    async def invalid_response(*_args, **_kwargs):
        from app.providers.contract import ProviderResponse

        return ProviderResponse(
            request_id=uuid.uuid4(),
            provider_key="mock",
            model_key="mock-sim-1",
            output="{}",
            structured_output={"summary": "missing the required shape"},
            finish_reason="stop",
            usage={},
            execution_metadata={
                "provider_type": "mock",
                "deterministic": True,
                "mock_provider_version": "1",
                "execution_mode": "simulation",
            },
        )

    with patch("app.application.runtime.invoke_model_profile", new=AsyncMock(side_effect=invalid_response)):
        with pytest.raises(RuntimeExecutionError):
            asyncio.run(execute_run(session, ExecutionRequest(run_id=run.id)))
    session.expire_all()
    stored = session.get(ResearchRun, run.id)
    assert stored.status == RunStatus.FAILED
    step = session.scalar(select(ResearchRunStep).where(ResearchRunStep.run_id == run.id))
    assert step is not None
    assert step.status == "failed"
    assert step.error_code == "result_invalid"


def test_runtime_refuses_invalid_bindings_before_running(session: Session):
    run = _laboratory(session)
    stored = session.get(ResearchRun, run.id)
    broken = copy.deepcopy(stored.approved_plan)
    broken["steps"] = []
    stored.approved_plan = broken
    session.commit()
    with pytest.raises(RuntimeExecutionError):
        asyncio.run(execute_run(session, ExecutionRequest(run_id=run.id)))
    session.expire_all()
    assert session.get(ResearchRun, run.id).status == RunStatus.PLAN_APPROVED
    assert session.scalar(select(func.count()).select_from(ResearchRunStep)) == 0

    ready = _laboratory(session, suffix="ready")
    explorer = session.scalar(select(Agent).where(Agent.slug == "explorer-ready"))
    change_agent_status(
        session,
        AgentStatusChange(
            agent_id=explorer.id,
            status=AgentStatus.DISABLED,
            occurred_at=WHEN,
            actor_type="human",
            actor_id="runtime-clerk",
        ),
    )
    session.commit()
    with pytest.raises(RuntimeExecutionError, match="not active"):
        asyncio.run(execute_run(session, ExecutionRequest(run_id=ready.id)))
    assert session.get(ResearchRun, ready.id).status == RunStatus.PLAN_APPROVED

    revoked = _laboratory(session, suffix="revoked")
    explorer_step = session.get(ResearchRun, revoked.id).approved_plan["steps"][0]
    live_assignment = session.scalar(
        select(AgentRoleAssignment).where(
            AgentRoleAssignment.agent_id == uuid.UUID(explorer_step["agent_id"]),
            AgentRoleAssignment.revoked_at.is_(None),
        )
    )
    revoke_assignment(
        session,
        RevocationDraft(
            assignment_id=live_assignment.id,
            occurred_at=datetime(2026, 8, 4, 11, 0, tzinfo=UTC),
            actor_type="human",
            actor_id="runtime-clerk",
        ),
    )
    session.commit()
    with pytest.raises(RuntimeExecutionError, match="does not hold"):
        asyncio.run(execute_run(session, ExecutionRequest(run_id=revoked.id)))
    assert session.get(ResearchRun, revoked.id).status == RunStatus.PLAN_APPROVED


def test_concurrent_execution_creates_one_cycle(migrated_database: str, session: Session):
    run = _laboratory(session)
    engine = create_engine(migrated_database, pool_pre_ping=True)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    errors: dict[str, object] = {}
    barrier = threading.Barrier(2)

    def run_one(name: str) -> None:
        db = factory()
        try:
            barrier.wait(5)
            asyncio.run(execute_run(db, ExecutionRequest(run_id=run.id)))
            errors[name] = "ok"
        except RuntimeExecutionError as exc:
            errors[name] = exc
            db.rollback()
        except Exception as exc:
            errors[name] = exc
            db.rollback()
        finally:
            db.close()

    threads = (
        threading.Thread(target=run_one, args=("first",)),
        threading.Thread(target=run_one, args=("second",)),
    )
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(20)
    engine.dispose()
    assert sorted(type(item).__name__ for item in errors.values()) == ["RuntimeExecutionError", "str"]
    assert session.scalar(
        select(func.count()).select_from(ResearchRunStep).where(ResearchRunStep.run_id == run.id)
    ) == 4
    assert session.scalar(
        select(func.count())
        .select_from(ResearchEvent)
        .where(ResearchEvent.event_type == "research.run.execution_started")
    ) == 1


def test_runtime_rejects_a_missing_or_unusable_profile(session: Session):
    missing = _laboratory(session, suffix="missing")
    plan = copy.deepcopy(session.get(ResearchRun, missing.id).approved_plan)
    plan["steps"][0]["model_profile_id"] = str(uuid.uuid4())
    session.get(ResearchRun, missing.id).approved_plan = plan
    session.commit()
    with pytest.raises(RuntimeExecutionError, match="not active"):
        asyncio.run(execute_run(session, ExecutionRequest(run_id=missing.id)))
    assert session.get(ResearchRun, missing.id).status == RunStatus.PLAN_APPROVED

    wrong = _laboratory(session, suffix="version")
    version_plan = copy.deepcopy(session.get(ResearchRun, wrong.id).approved_plan)
    version_plan["steps"][0]["model_profile_version"] = 9
    session.get(ResearchRun, wrong.id).approved_plan = version_plan
    session.commit()
    with pytest.raises(RuntimeExecutionError, match="not active"):
        asyncio.run(execute_run(session, ExecutionRequest(run_id=wrong.id)))

    unknown = _laboratory(session, suffix="provider")
    explorer_id = uuid.UUID(session.get(ResearchRun, unknown.id).approved_plan["steps"][0]["agent_id"])
    foreign_profile = uuid.uuid4()
    session.execute(
        text(
            """
            INSERT INTO agent_model_profiles (
                id, agent_id, profile_key, version, provider_key, model_key,
                display_name, configuration, status, is_default
            ) VALUES (
                :id, :agent_id, 'alternate', 1, 'missing', 'mock-sim-1',
                'Unregistered', '{}'::jsonb, 'active'::agent_model_profile_status, false
            )
            """
        ),
        {"id": foreign_profile, "agent_id": explorer_id},
    )
    foreign_plan = copy.deepcopy(session.get(ResearchRun, unknown.id).approved_plan)
    foreign_plan["steps"][0]["model_profile_id"] = str(foreign_profile)
    foreign_plan["steps"][0]["model_profile_version"] = 1
    session.get(ResearchRun, unknown.id).approved_plan = foreign_plan
    session.commit()
    with pytest.raises(RuntimeExecutionError, match="mock provider"):
        asyncio.run(execute_run(session, ExecutionRequest(run_id=unknown.id)))
    assert session.get(ResearchRun, unknown.id).status == RunStatus.PLAN_APPROVED


async def _unexpected_step(*_args, **_kwargs):
    raise RuntimeError("boom")


def _failure_events(session: Session, run_id: uuid.UUID, event_type: str) -> int:
    return session.scalar(
        select(func.count())
        .select_from(ResearchEvent)
        .where(ResearchEvent.subject_id == run_id, ResearchEvent.event_type == event_type)
    )


def test_unexpected_exception_after_start_records_failure(session: Session):
    run = _laboratory(session, suffix="boom")
    with patch.object(runtime_module, "_execute_step", _unexpected_step):
        with pytest.raises(RuntimeError, match="boom"):
            asyncio.run(execute_run(session, ExecutionRequest(run_id=run.id)))
    session.expire_all()
    stored = session.get(ResearchRun, run.id)
    assert stored.status == RunStatus.FAILED
    assert stored.failure_reason == "unexpected_error"
    event = session.scalar(
        select(ResearchEvent).where(
            ResearchEvent.subject_id == run.id,
            ResearchEvent.event_type == "research.run.execution_failed",
        )
    )
    assert event is not None
    assert event.payload["reason"] == "unexpected_error"


def test_failure_transition_error_does_not_claim_failed(session: Session):
    run = _laboratory(session, suffix="nofail")
    real_transition = runtime_module.transition_run

    def reject_failed(bound_session, draft):
        if draft.target == RunStatus.FAILED:
            raise OperationalError("UPDATE research_runs", {}, Exception("db unavailable"))
        return real_transition(bound_session, draft)

    with (
        patch.object(runtime_module, "_execute_step", _unexpected_step),
        patch.object(runtime_module, "transition_run", reject_failed),
    ):
        with pytest.raises(RuntimeExecutionError, match="was not recorded") as caught:
            asyncio.run(execute_run(session, ExecutionRequest(run_id=run.id)))
    assert isinstance(caught.value.__cause__, OperationalError)
    assert isinstance(caught.value.__cause__.__cause__, RuntimeError)
    session.expire_all()
    assert session.get(ResearchRun, run.id).status == RunStatus.RUNNING
    assert _failure_events(session, run.id, "research.run.execution_failed") == 0
    assert _failure_events(session, run.id, "research.run.failed") == 0


def test_recovery_event_write_rolls_back_the_failure(session: Session):
    run = _laboratory(session, suffix="noevent")
    real_record = runtime_module.record_event

    def reject_recovery_event(bound_session, draft):
        if draft.event_type == "research.run.execution_failed":
            raise RuntimeError("event write failed")
        return real_record(bound_session, draft)

    with (
        patch.object(runtime_module, "_execute_step", _unexpected_step),
        patch.object(runtime_module, "record_event", reject_recovery_event),
    ):
        with pytest.raises(RuntimeExecutionError, match="was not recorded") as caught:
            asyncio.run(execute_run(session, ExecutionRequest(run_id=run.id)))
    assert isinstance(caught.value.__cause__, RuntimeError)
    assert caught.value.__cause__.args == ("event write failed",)
    assert isinstance(caught.value.__cause__.__cause__, RuntimeError)
    session.expire_all()
    stored = session.get(ResearchRun, run.id)
    assert stored.status == RunStatus.RUNNING
    assert stored.failure_reason is None
    assert _failure_events(session, run.id, "research.run.execution_failed") == 0
    assert _failure_events(session, run.id, "research.run.failed") == 0


def _move(session: Session, run: ResearchRun, target: RunStatus) -> None:
    transition_run(
        session,
        TransitionDraft(
            run_id=run.id,
            target=target,
            actor_type="system",
            actor_id="research-runtime",
            occurred_at=WHEN,
        ),
    )
    session.commit()


def test_startup_recovery_fails_interrupted_runs_once(session: Session):
    running = _laboratory(session, suffix="running")
    plan = copy.deepcopy(session.get(ResearchRun, running.id).approved_plan)
    _move(session, running, RunStatus.RUNNING)
    saved_output = {
        "schema_version": 1,
        "summary": "saved",
        "findings": [{"statement": "kept"}],
        "uncertainties": ["open"],
        "limitations": ["simulated"],
        "counterarguments": [],
        "source_references": [],
        "recommendations": [],
        "simulation": True,
    }
    phases = {
        "explorer": "exploration",
        "analyst": "analysis",
        "critic": "critique",
        "synthesizer": "synthesis",
    }
    for spec, status, output in (
        (plan["steps"][0], "succeeded", saved_output),
        (plan["steps"][1], "running", None),
        (plan["steps"][2], "pending", None),
    ):
        session.add(
            ResearchRunStep(
                run_id=running.id,
                sequence=spec["sequence"],
                phase=phases[spec["role_key"]],
                role_key=spec["role_key"],
                agent_id=uuid.UUID(spec["agent_id"]),
                role_id=uuid.UUID(spec["role_id"]),
                role_version=1,
                model_profile_id=uuid.UUID(spec["model_profile_id"]),
                model_profile_version=spec["model_profile_version"],
                provider_key="mock",
                model_key="mock-sim-1",
                status=status,
                input_payload={"task": spec["task"]},
                output_payload=output if output is not None else null(),
                output_schema_version=1 if output is not None else None,
                execution_metadata={"provider_type": "mock"},
            )
        )
    session.commit()

    critique = _laboratory(session, suffix="critique")
    _move(session, critique, RunStatus.RUNNING)
    _move(session, critique, RunStatus.CRITIQUE)
    synthesis = _laboratory(session, suffix="synthesis")
    _move(session, synthesis, RunStatus.RUNNING)
    _move(session, synthesis, RunStatus.CRITIQUE)
    _move(session, synthesis, RunStatus.SYNTHESIS)
    review = _laboratory(session, suffix="review")
    _move(session, review, RunStatus.RUNNING)
    _move(session, review, RunStatus.CRITIQUE)
    _move(session, review, RunStatus.SYNTHESIS)
    _move(session, review, RunStatus.REVIEW_REQUIRED)

    recovered = set(recover_interrupted_runs(session))
    assert recovered == {running.id, critique.id, synthesis.id}
    session.expire_all()

    stored = session.get(ResearchRun, running.id)
    assert stored.status == RunStatus.FAILED
    assert stored.failure_reason == "execution_interrupted"
    assert stored.approved_plan == plan
    steps = list(
        session.scalars(
            select(ResearchRunStep)
            .where(ResearchRunStep.run_id == running.id)
            .order_by(ResearchRunStep.sequence)
        ).all()
    )
    assert [step.status for step in steps] == ["succeeded", "failed", "failed"]
    assert steps[0].output_payload == saved_output
    assert steps[1].output_payload is None
    assert steps[1].error_code == "execution_interrupted"
    assert steps[2].output_payload is None
    assert _failure_events(session, running.id, "research.run.execution_failed") == 1
    assert _failure_events(session, running.id, "research.run.step_failed") == 2
    assert session.get(ResearchRun, critique.id).status == RunStatus.FAILED
    assert session.get(ResearchRun, synthesis.id).status == RunStatus.FAILED
    assert session.get(ResearchRun, review.id).status == RunStatus.REVIEW_REQUIRED
    assert _failure_events(session, review.id, "research.run.execution_failed") == 0

    assert recover_interrupted_runs(session) == []
    session.expire_all()
    assert _failure_events(session, running.id, "research.run.execution_failed") == 1
    assert _failure_events(session, critique.id, "research.run.execution_failed") == 1
    assert session.get(ResearchRun, review.id).status == RunStatus.REVIEW_REQUIRED

    with pytest.raises(RuntimeExecutionError, match="not awaiting execution"):
        asyncio.run(execute_run(session, ExecutionRequest(run_id=running.id)))
    session.expire_all()
    assert session.get(ResearchRun, running.id).status == RunStatus.FAILED
    assert _failure_events(session, running.id, "research.run.execution_failed") == 1
