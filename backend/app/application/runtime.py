import json
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.application.events import record_event
from app.application.model_profiles import ProfileInvocation, invoke_model_profile
from app.application.runs import TransitionDraft, transition_run
from app.domain.agents import AgentStatus, RoleStatus
from app.domain.events import ActorType, EventDraft, EventRecordError, validate_event_input
from app.domain.model_profiles import ProfileStatus
from app.domain.runtime import (
    OUTPUT_SCHEMA_VERSION,
    ApprovedPlan,
    PlanStep,
    RuntimeExecutionError,
    agent_result_schema,
    parse_approved_plan,
)
from app.domain.runs import RunStatus, RunWorkflowError
from app.infrastructure.models import (
    Agent,
    AgentModelProfile,
    AgentRole,
    AgentRoleAssignment,
    ResearchRun,
    ResearchRunStep,
)
from app.providers.contract import STRUCTURED_OUTPUT
from app.providers.errors import ProviderError
from app.providers.schema import matches_schema

_RUNTIME_ACTOR = "research-runtime"


@dataclass(frozen=True, slots=True)
class ResolvedStep:
    sequence: int
    phase: str
    role_key: str
    agent_id: uuid.UUID
    role_id: uuid.UUID
    role_version: int
    model_profile_id: uuid.UUID
    model_profile_version: int
    provider_key: str
    model_key: str
    task: str
    research_input: dict
    simulation_fault: str | None


@dataclass(frozen=True, slots=True)
class ExecutionRequest:
    run_id: uuid.UUID
    actor_type: str = ActorType.SYSTEM.value
    actor_id: str = _RUNTIME_ACTOR


async def execute_run(session: Session, request: ExecutionRequest) -> ResearchRun:
    """Run one approved plan. This service commits each short transaction."""

    try:
        resolved, correlation_id = _begin(session, request)
    except RuntimeExecutionError:
        session.rollback()
        raise
    completed: list[dict] = []
    try:
        current_phase = "running"
        for step in resolved:
            if step.phase == "critique" and current_phase != "critique":
                _transition(session, request, RunStatus.CRITIQUE, correlation_id)
                current_phase = "critique"
            if step.phase == "synthesis" and current_phase != "synthesis":
                _transition(session, request, RunStatus.SYNTHESIS, correlation_id)
                current_phase = "synthesis"
            completed.append(await _execute_step(session, request, correlation_id, step, completed))
        _finish(session, request, correlation_id, completed)
    except Exception as exc:
        _ensure_failed(session, request, correlation_id, exc)
        raise
    run = session.get(ResearchRun, request.run_id)
    if run is None:
        raise RuntimeExecutionError("Research run not found")
    return run


_INTERRUPTED = frozenset({RunStatus.RUNNING, RunStatus.CRITIQUE, RunStatus.SYNTHESIS})
_OPEN_STEP = frozenset({"pending", "running"})


def recover_interrupted_runs(session: Session) -> list[uuid.UUID]:
    """Fail runs left in progress by a backend process that has already stopped.

    Call this once when the single Foundation process starts, before it accepts
    work. A second call is a no-op. This is not safe if another process is
    still executing one of these runs.
    """

    run_ids = list(
        session.scalars(
            select(ResearchRun.id).where(ResearchRun.status.in_(_INTERRUPTED)).order_by(ResearchRun.id)
        ).all()
    )
    recovered: list[uuid.UUID] = []
    for run_id in run_ids:
        if _record_execution_failure(
            session,
            run_id,
            correlation_id=None,
            reason="execution_interrupted",
            actor_type=ActorType.SYSTEM.value,
            actor_id=_RUNTIME_ACTOR,
        ):
            recovered.append(run_id)
    return recovered


def get_run_step(session: Session, step_id: uuid.UUID) -> ResearchRunStep | None:
    statement = (
        select(ResearchRunStep)
        .options(joinedload(ResearchRunStep.agent), joinedload(ResearchRunStep.role))
        .where(ResearchRunStep.id == step_id)
    )
    return session.scalars(statement).unique().one_or_none()


def list_run_steps(session: Session, run_id: uuid.UUID) -> list[ResearchRunStep] | None:
    if session.get(ResearchRun, run_id) is None:
        return None
    statement = (
        select(ResearchRunStep)
        .options(joinedload(ResearchRunStep.agent), joinedload(ResearchRunStep.role))
        .where(ResearchRunStep.run_id == run_id)
        .order_by(ResearchRunStep.sequence, ResearchRunStep.id)
    )
    return list(session.scalars(statement).unique().all())


def _begin(session: Session, request: ExecutionRequest) -> tuple[tuple[ResolvedStep, ...], uuid.UUID]:
    run = session.scalar(
        select(ResearchRun)
        .where(ResearchRun.id == request.run_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if run is None:
        raise RuntimeExecutionError("Research run not found")
    if run.status != RunStatus.PLAN_APPROVED:
        raise RuntimeExecutionError("This research run is not awaiting execution")
    if session.scalar(
        select(ResearchRunStep.id).where(ResearchRunStep.run_id == run.id).limit(1)
    ) is not None:
        raise RuntimeExecutionError("This research run already has execution steps")
    plan = parse_approved_plan(run.approved_plan)
    resolved = tuple(_resolve_step(session, plan, step) for step in plan.steps)
    if run.correlation_id is None:
        run.correlation_id = uuid.uuid4()
        session.flush()
    correlation_id = run.correlation_id
    _transition(session, request, RunStatus.RUNNING, correlation_id, commit=False)
    _event(
        session,
        event_type="research.run.execution_started",
        run_id=run.id,
        correlation_id=correlation_id,
        actor_type=request.actor_type,
        actor_id=request.actor_id,
        payload={
            "run_id": str(run.id),
            "phase": "running",
            "provider_key": "mock",
            "step_count": len(resolved),
        },
    )
    session.commit()
    return resolved, correlation_id


def _resolve_step(session: Session, plan: ApprovedPlan, step: PlanStep) -> ResolvedStep:
    agent = session.get(Agent, step.agent_id)
    if agent is None or agent.status != AgentStatus.ACTIVE:
        raise RuntimeExecutionError("The assigned agent is not active")
    role = session.get(AgentRole, step.role_id)
    if role is None or role.status != RoleStatus.ACTIVE or role.role_key != step.role_key:
        raise RuntimeExecutionError("The assigned role version is not active")
    assignment = session.scalar(
        select(AgentRoleAssignment.id).where(
            AgentRoleAssignment.agent_id == agent.id,
            AgentRoleAssignment.role_id == role.id,
            AgentRoleAssignment.revoked_at.is_(None),
        )
    )
    if assignment is None:
        raise RuntimeExecutionError("The agent does not hold the assigned role version")
    profile = session.get(AgentModelProfile, step.model_profile_id)
    if (
        profile is None
        or profile.agent_id != agent.id
        or profile.version != step.model_profile_version
        or profile.status != ProfileStatus.ACTIVE
    ):
        raise RuntimeExecutionError("The model profile version is not active for this agent")
    if profile.provider_key != "mock":
        raise RuntimeExecutionError("This runtime only executes the mock provider")
    return ResolvedStep(
        sequence=step.sequence,
        phase=step.phase,
        role_key=step.role_key,
        agent_id=agent.id,
        role_id=role.id,
        role_version=role.version,
        model_profile_id=profile.id,
        model_profile_version=profile.version,
        provider_key=profile.provider_key,
        model_key=profile.model_key,
        task=step.task,
        research_input=step.research_input,
        simulation_fault=step.simulation_fault,
    )


async def _execute_step(
    session: Session,
    request: ExecutionRequest,
    correlation_id: uuid.UUID,
    step: ResolvedStep,
    prior: list[dict],
) -> dict:
    now = datetime.now(UTC)
    payload = _input_payload(step, prior)
    record = ResearchRunStep(
        id=uuid.uuid4(),
        run_id=request.run_id,
        sequence=step.sequence,
        phase=step.phase,
        role_key=step.role_key,
        agent_id=step.agent_id,
        role_id=step.role_id,
        role_version=step.role_version,
        model_profile_id=step.model_profile_id,
        model_profile_version=step.model_profile_version,
        provider_key=step.provider_key,
        model_key=step.model_key,
        status="pending",
        input_payload=payload,
        execution_metadata={},
        created_at=now,
    )
    session.add(record)
    _step_event(
        session,
        "research.run.step_created",
        request,
        correlation_id,
        record,
        step,
        actor_is_agent=False,
    )
    session.commit()
    record.status = "running"
    record.started_at = datetime.now(UTC)
    _step_event(
        session,
        "research.run.step_started",
        request,
        correlation_id,
        record,
        step,
        actor_is_agent=True,
    )
    session.commit()
    try:
        response = await invoke_model_profile(
            session,
            ProfileInvocation(
                profile_id=step.model_profile_id,
                role_key=step.role_key,
                system_instruction=(
                    "Simulated research role. Return only the structured result. "
                    "Do not invent sources, publications, experiments, or observations."
                ),
                user_input=json.dumps(payload, ensure_ascii=False, sort_keys=True),
                request_id=uuid.uuid4(),
                structured_output_schema=agent_result_schema(step.role_key),
                metadata=(
                    {"simulation_fault": step.simulation_fault}
                    if step.simulation_fault is not None
                    else None
                ),
                requested_capabilities=frozenset({STRUCTURED_OUTPUT}),
            ),
        )
        output = response.structured_output
        if not isinstance(output, dict) or not matches_schema(output, agent_result_schema(step.role_key)):
            raise RuntimeExecutionError("The provider result does not match the result schema")
        if output.get("source_references") != [] or output.get("simulation") is not True:
            raise RuntimeExecutionError("The provider result does not match the result schema")
        metadata = response.execution_metadata
        if (
            metadata.get("provider_type") != "mock"
            or metadata.get("deterministic") is not True
            or metadata.get("execution_mode") != "simulation"
            or not metadata.get("mock_provider_version")
        ):
            raise RuntimeExecutionError("The provider result is not marked as a simulation")
    except Exception as exc:
        _fail_step(session, request, correlation_id, record, step, exc)
        _transition(
            session,
            request,
            RunStatus.FAILED,
            correlation_id,
            failure_reason=_failure_reason(exc),
            execution_event="research.run.execution_failed",
        )
        raise RuntimeExecutionError("The research runtime stopped after a step failed") from exc
    record.status = "succeeded"
    record.output_payload = output
    record.output_schema_version = OUTPUT_SCHEMA_VERSION
    record.execution_metadata = metadata
    record.completed_at = datetime.now(UTC)
    _step_event(
        session,
        "research.run.step_completed",
        request,
        correlation_id,
        record,
        step,
        actor_is_agent=True,
    )
    session.commit()
    return {"step_id": str(record.id), "role_key": step.role_key, "output": output}


def _finish(
    session: Session,
    request: ExecutionRequest,
    correlation_id: uuid.UUID,
    completed: list[dict],
) -> None:
    critic_points = [
        {"step_id": item["step_id"], "text": text}
        for item in completed
        if item["role_key"] == "critic"
        for text in item["output"]["counterarguments"]
    ]
    synthesis = next(item for item in completed if item["role_key"] == "synthesizer")
    summary = {
        "schema_version": OUTPUT_SCHEMA_VERSION,
        "simulation": True,
        "provider_type": "mock",
        "summary": synthesis["output"]["summary"],
        "findings": [
            {"step_id": item["step_id"], "role_key": item["role_key"], "items": item["output"]["findings"]}
            for item in completed
        ],
        "uncertainties": [
            {"step_id": item["step_id"], "role_key": item["role_key"], "items": item["output"]["uncertainties"]}
            for item in completed
        ],
        "limitations": [
            {"step_id": item["step_id"], "role_key": item["role_key"], "items": item["output"]["limitations"]}
            for item in completed
        ],
        "counterarguments": critic_points,
        "source_references": [],
        "recommendations": synthesis["output"]["recommendations"],
        "step_ids": [item["step_id"] for item in completed],
        "disagreement_preserved": True,
    }
    _transition(
        session,
        request,
        RunStatus.REVIEW_REQUIRED,
        correlation_id,
        commit=False,
        execution_event="research.run.execution_completed",
    )
    run = session.get(ResearchRun, request.run_id)
    if run is None:
        raise RuntimeExecutionError("Research run not found")
    run.result_summary = summary
    run.execution_metadata = {
        "provider_type": "mock",
        "deterministic": True,
        "execution_mode": "simulation",
        "step_count": len(completed),
    }
    session.commit()


def _fail_step(
    session: Session,
    request: ExecutionRequest,
    correlation_id: uuid.UUID,
    record: ResearchRunStep,
    step: ResolvedStep,
    exc: Exception,
) -> None:
    session.rollback()
    stored = session.get(ResearchRunStep, record.id)
    if stored is None:
        return
    stored.status = "failed"
    stored.error_code = _error_code(exc)
    stored.completed_at = datetime.now(UTC)
    _step_event(
        session,
        "research.run.step_failed",
        request,
        correlation_id,
        stored,
        step,
        actor_is_agent=True,
    )
    session.commit()


def _ensure_failed(
    session: Session,
    request: ExecutionRequest,
    correlation_id: uuid.UUID,
    exc: Exception,
) -> None:
    """Commit FAILED and its event, or raise without claiming that the run failed."""

    try:
        _record_execution_failure(
            session,
            request.run_id,
            correlation_id=correlation_id,
            reason=_failure_reason(exc),
            actor_type=request.actor_type,
            actor_id=request.actor_id,
        )
    except Exception as recovery_exc:
        if recovery_exc.__cause__ is None:
            recovery_exc.__cause__ = exc
        raise RuntimeExecutionError("The research run failure was not recorded") from recovery_exc


def _record_execution_failure(
    session: Session,
    run_id: uuid.UUID,
    *,
    correlation_id: uuid.UUID | None,
    reason: str,
    actor_type: str,
    actor_id: str,
) -> bool:
    session.rollback()
    run = session.scalar(
        select(ResearchRun)
        .where(ResearchRun.id == run_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if run is None:
        raise RuntimeExecutionError("Research run not found")
    if run.status not in _INTERRUPTED:
        session.rollback()
        return False
    if run.correlation_id is None:
        run.correlation_id = correlation_id or uuid.uuid4()
        session.flush()
    active_correlation = run.correlation_id
    try:
        transition_run(
            session,
            TransitionDraft(
                run_id=run_id,
                target=RunStatus.FAILED,
                actor_type=actor_type,
                actor_id=actor_id,
                occurred_at=datetime.now(UTC),
                failure_reason=reason,
            ),
        )
        open_steps = session.scalars(
            select(ResearchRunStep)
            .where(
                ResearchRunStep.run_id == run_id,
                ResearchRunStep.status.in_(_OPEN_STEP),
            )
            .with_for_update()
        ).all()
        for step in open_steps:
            step.status = "failed"
            step.error_code = "execution_interrupted"
            if step.completed_at is None:
                step.completed_at = datetime.now(UTC)
            _event(
                session,
                event_type="research.run.step_failed",
                run_id=run_id,
                correlation_id=active_correlation,
                actor_type=actor_type,
                actor_id=actor_id,
                payload={
                    "run_id": str(run_id),
                    "step_id": str(step.id),
                    "sequence": step.sequence,
                    "phase": step.phase,
                    "reason": "execution_interrupted",
                },
            )
        _event(
            session,
            event_type="research.run.execution_failed",
            run_id=run_id,
            correlation_id=active_correlation,
            actor_type=actor_type,
            actor_id=actor_id,
            payload={"run_id": str(run_id), "phase": RunStatus.FAILED.value, "reason": reason},
        )
        session.commit()
    except Exception:
        session.rollback()
        raise
    return True


def _transition(
    session: Session,
    request: ExecutionRequest,
    target: RunStatus,
    correlation_id: uuid.UUID,
    *,
    commit: bool = True,
    failure_reason: str | None = None,
    execution_event: str | None = None,
) -> None:
    try:
        transition_run(
            session,
            TransitionDraft(
                run_id=request.run_id,
                target=target,
                actor_type=request.actor_type,
                actor_id=request.actor_id,
                occurred_at=datetime.now(UTC),
                failure_reason=failure_reason,
            ),
        )
    except RunWorkflowError as exc:
        raise RuntimeExecutionError(str(exc)) from exc
    if execution_event is not None:
        _event(
            session,
            event_type=execution_event,
            run_id=request.run_id,
            correlation_id=correlation_id,
            actor_type=request.actor_type,
            actor_id=request.actor_id,
            payload={"run_id": str(request.run_id), "phase": target.value},
        )
    if commit:
        session.commit()


def _input_payload(step: ResolvedStep, prior: list[dict]) -> dict:
    return {
        "schema_version": 1,
        "task": step.task,
        "input": step.research_input,
        "prior_steps": [
            {
                "step_id": item["step_id"],
                "role_key": item["role_key"],
                "summary": item["output"]["summary"],
                "findings": item["output"]["findings"],
                "uncertainties": item["output"]["uncertainties"],
                "limitations": item["output"]["limitations"],
                "counterarguments": item["output"]["counterarguments"],
            }
            for item in prior
        ],
    }


def _step_event(
    session: Session,
    event_type: str,
    request: ExecutionRequest,
    correlation_id: uuid.UUID,
    record: ResearchRunStep,
    step: ResolvedStep,
    *,
    actor_is_agent: bool,
) -> None:
    _event(
        session,
        event_type=event_type,
        run_id=request.run_id,
        correlation_id=correlation_id,
        actor_type=ActorType.AGENT.value if actor_is_agent else request.actor_type,
        actor_id=str(step.agent_id) if actor_is_agent else request.actor_id,
        payload={
            "run_id": str(request.run_id),
            "step_id": str(record.id),
            "sequence": step.sequence,
            "phase": step.phase,
            "profile_id": str(step.model_profile_id),
            "profile_version": step.model_profile_version,
            "provider_key": step.provider_key,
            "model_key": step.model_key,
        },
    )


def _event(
    session: Session,
    *,
    event_type: str,
    run_id: uuid.UUID,
    correlation_id: uuid.UUID,
    actor_type: str,
    actor_id: str,
    payload: dict,
) -> None:
    draft = EventDraft(
        event_type=event_type,
        schema_version=1,
        occurred_at=datetime.now(UTC),
        actor_type=actor_type,
        actor_id=actor_id,
        subject_type="research_run",
        subject_id=run_id,
        correlation_id=correlation_id,
        payload=payload,
    )
    try:
        validate_event_input(draft)
    except EventRecordError as exc:
        raise RuntimeExecutionError(str(exc)) from exc
    record_event(session, draft)


def _error_code(exc: Exception) -> str:
    if isinstance(exc, ProviderError):
        return exc.code[:80]
    if isinstance(exc, RuntimeExecutionError):
        return "result_invalid"
    return "unexpected_error"


def _failure_reason(exc: Exception) -> str:
    if isinstance(exc, ProviderError):
        return f"Research step failed: {exc.code}"
    if isinstance(exc, RuntimeExecutionError):
        return "Research step failed: result_invalid"
    return "unexpected_error"
