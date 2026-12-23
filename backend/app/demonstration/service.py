"""Prepare and review one PROJECT SENTIENCE demonstration through existing services."""

import asyncio
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.application.agents import (
    AgentDraft,
    AgentStatusChange,
    AssignmentDraft,
    assign_role,
    change_agent_status,
    ensure_default_roles,
    register_agent,
)
from app.application.model_profiles import (
    ProfileDraft,
    ProfileStatusChange,
    change_model_profile_status,
    create_model_profile,
)
from app.application.runtime import ExecutionRequest, execute_run
from app.application.runs import RunDraft, TransitionDraft, create_run, transition_run
from app.demonstration.scenario import (
    NOTICES,
    PARTICIPANTS,
    PLAN_CONSTRAINTS,
    PLAN_SCOPE,
    PROFILE_KEY,
    QUESTION_SLUG,
    RUN_OBJECTIVE,
    RUN_TITLE,
    SCENARIO_ID,
    SCENARIO_VERSION,
    MODEL_KEY,
    research_input,
)
from app.domain.agents import AgentStatus, default_role_id
from app.domain.events import ActorType, _ACTOR_ID_PATTERN
from app.domain.model_profiles import ProfileStatus
from app.domain.runtime import parse_approved_plan
from app.domain.runs import ReviewDecision, RunStatus, RunWorkflowError, parse_review_decision
from app.infrastructure.models import (
    Agent,
    AgentModelProfile,
    AgentRoleAssignment,
    ResearchProject,
    ResearchQuestion,
    ResearchRun,
)


class DemonstrationError(ValueError):
    """The demonstration command cannot proceed without breaking a laboratory rule."""


def prepare_demonstration(
    session: Session,
    *,
    actor_id: str,
    occurred_at: datetime,
) -> ResearchRun:
    """Register the four participants and propose one plan. Do not approve it."""

    person = _person(actor_id)
    question = _question(session)
    _require_time(occurred_at)
    ensure_default_roles(session)
    session.flush()
    bound = []
    material = research_input()
    for participant in PARTICIPANTS:
        agent = _ensure_agent(session, participant, person, occurred_at)
        _ensure_assignment(session, agent, participant.role_key, person, occurred_at)
        profile = _ensure_profile(session, agent, person, occurred_at)
        bound.append((participant, agent, profile))
    run = _find_run(session)
    if run is None:
        run = create_run(
            session,
            RunDraft(
                question_id=question.id,
                title=RUN_TITLE,
                objective=RUN_OBJECTIVE,
                created_by_type=ActorType.HUMAN.value,
                created_by_id=person,
                occurred_at=occurred_at,
                correlation_id=SCENARIO_ID,
            ),
        )
    if run.status == RunStatus.CREATED:
        plan = _plan(bound, material)
        parse_approved_plan(plan)
        transition_run(
            session,
            TransitionDraft(
                run_id=run.id,
                target=RunStatus.PLAN_PROPOSED,
                actor_type=ActorType.HUMAN.value,
                actor_id=person,
                occurred_at=occurred_at,
                proposed_plan=plan,
            ),
        )
    session.commit()
    return run


def approve_demonstration(
    session: Session,
    *,
    actor_id: str,
    occurred_at: datetime,
) -> ResearchRun:
    """Approve the proposed plan as the named person. Refuse to invent a plan."""

    person = _person(actor_id)
    _require_time(occurred_at)
    run = _require_run(session)
    if run.status == RunStatus.PLAN_PROPOSED:
        if not isinstance(run.proposed_plan, dict) or not run.proposed_plan:
            raise DemonstrationError("The demonstration has no proposed plan to approve")
        parse_approved_plan(run.proposed_plan)
        transition_run(
            session,
            TransitionDraft(
                run_id=run.id,
                target=RunStatus.PLAN_APPROVED,
                actor_type=ActorType.HUMAN.value,
                actor_id=person,
                occurred_at=occurred_at,
                approved_plan=run.proposed_plan,
            ),
        )
        session.commit()
        return run
    if run.status in {
        RunStatus.PLAN_APPROVED,
        RunStatus.RUNNING,
        RunStatus.CRITIQUE,
        RunStatus.SYNTHESIS,
        RunStatus.REVIEW_REQUIRED,
        RunStatus.COMPLETED,
        RunStatus.FAILED,
        RunStatus.CANCELLED,
        RunStatus.BUDGET_EXHAUSTED,
    }:
        return run
    raise DemonstrationError("Prepare the demonstration before asking a person to approve it")


def execute_demonstration(session: Session) -> ResearchRun:
    """Run the approved plan through the research runtime. Do not approve or review it."""

    run = _require_run(session)
    if run.status != RunStatus.PLAN_APPROVED:
        raise DemonstrationError(
            "Execution requires a human-approved plan and does not run again once it has started"
        )
    return asyncio.run(execute_run(session, ExecutionRequest(run_id=run.id)))


def review_demonstration(
    session: Session,
    *,
    actor_id: str,
    decision: str,
    occurred_at: datetime,
) -> ResearchRun:
    """Record the named person's decision. Do not choose one when it is missing."""

    person = _person(actor_id)
    _require_time(occurred_at)
    parsed = _decision(decision)
    run = _require_run(session)
    if run.status == RunStatus.COMPLETED:
        current = (run.result_summary or {}).get("review_decision")
        if current == parsed.value:
            return run
        raise DemonstrationError("This demonstration already has a different human review")
    if run.status != RunStatus.REVIEW_REQUIRED:
        raise DemonstrationError("Human review is available only after the runtime stops for review")
    if not isinstance(run.result_summary, dict) or not run.result_summary:
        raise DemonstrationError("The runtime did not leave a result summary to review")
    try:
        transition_run(
            session,
            TransitionDraft(
                run_id=run.id,
                target=RunStatus.COMPLETED,
                actor_type=ActorType.HUMAN.value,
                actor_id=person,
                occurred_at=occurred_at,
                review_decision=parsed.value,
                result_summary=run.result_summary,
            ),
        )
        session.commit()
    except RunWorkflowError as exc:
        session.rollback()
        current = _require_run(session)
        if current.status == RunStatus.COMPLETED:
            recorded = (current.result_summary or {}).get("review_decision")
            if recorded == parsed.value:
                return current
            raise DemonstrationError(
                "This demonstration already has a different human review"
            ) from exc
        raise DemonstrationError(str(exc)) from exc
    return run


def read_demonstration(session: Session) -> dict:
    """Read the registered question and any demonstration run already stored."""

    question = _question(session)
    project = question.project
    programme = project.programme
    run = _find_run(session)
    plan = None
    if run is not None:
        plan = run.approved_plan if isinstance(run.approved_plan, dict) else run.proposed_plan
    return {
        "scenario_id": SCENARIO_ID,
        "scenario_version": SCENARIO_VERSION,
        "programme_slug": programme.slug,
        "programme_title": programme.title,
        "project_slug": project.slug,
        "project_title": project.title,
        "question_id": question.id,
        "question_slug": question.slug,
        "question_title": question.title,
        "question_description": question.description,
        "run": None if run is None else _run_view(run),
        "positions": _positions(plan),
        "participants": _participants(session, plan),
        "notices": list(NOTICES),
    }


def _run_view(run: ResearchRun) -> dict:
    summary = run.result_summary if isinstance(run.result_summary, dict) else None
    decision = None if summary is None else summary.get("review_decision")
    return {
        "id": run.id,
        "status": run.status.value,
        "title": run.title,
        "objective": run.objective,
        "correlation_id": run.correlation_id,
        "failure_reason": run.failure_reason,
        "review_decision": decision if isinstance(decision, str) else None,
        "result_summary": summary,
    }


def _positions(plan: object) -> list[dict]:
    if not isinstance(plan, dict):
        return []
    steps = plan.get("steps")
    if not isinstance(steps, list) or not steps or not isinstance(steps[0], dict):
        return []
    raw_input = steps[0].get("input")
    if not isinstance(raw_input, dict):
        return []
    raw_positions = raw_input.get("positions")
    if not isinstance(raw_positions, list):
        return []
    positions = []
    for item in raw_positions:
        if not isinstance(item, dict):
            continue
        key = item.get("key")
        title = item.get("title")
        statement = item.get("statement")
        limit = item.get("limit")
        if not all(isinstance(value, str) and value for value in (key, title, statement, limit)):
            continue
        positions.append(
            {"key": key, "title": title, "statement": statement, "limit": limit}
        )
    return positions


def _participants(session: Session, plan: object) -> list[dict]:
    tasks = {}
    profiles = {}
    if isinstance(plan, dict) and isinstance(plan.get("steps"), list):
        for step in plan["steps"]:
            if not isinstance(step, dict):
                continue
            role_key = step.get("role_key")
            task = step.get("task")
            if isinstance(role_key, str) and isinstance(task, str):
                tasks[role_key] = task
            if isinstance(role_key, str):
                profiles[role_key] = {
                    "model_profile_id": step.get("model_profile_id"),
                    "model_profile_version": step.get("model_profile_version"),
                }
    rows = []
    for participant in PARTICIPANTS:
        agent = session.scalar(select(Agent).where(Agent.slug == participant.slug))
        profile = None
        if agent is not None:
            profile = session.scalar(
                select(AgentModelProfile).where(
                    AgentModelProfile.agent_id == agent.id,
                    AgentModelProfile.profile_key == PROFILE_KEY,
                    AgentModelProfile.status == ProfileStatus.ACTIVE,
                )
            )
        planned = profiles.get(participant.role_key, {})
        rows.append(
            {
                "role_key": participant.role_key,
                "slug": participant.slug,
                "display_name": None if agent is None else agent.display_name,
                "description": None if agent is None else agent.description,
                "status": None if agent is None else agent.status.value,
                "agent_id": None if agent is None else agent.id,
                "task": tasks.get(participant.role_key),
                "model_profile_id": None if profile is None else profile.id,
                "model_profile_version": None if profile is None else profile.version,
                "provider_key": None if profile is None else profile.provider_key,
                "model_key": None if profile is None else profile.model_key,
                "planned_profile_id": planned.get("model_profile_id"),
                "planned_profile_version": planned.get("model_profile_version"),
            }
        )
    return rows


def _ensure_agent(session: Session, participant, person: str, occurred_at: datetime) -> Agent:
    agent = session.scalar(select(Agent).where(Agent.slug == participant.slug))
    if agent is None:
        agent = register_agent(
            session,
            AgentDraft(
                slug=participant.slug,
                display_name=participant.display_name,
                agent_type="internal",
                description=participant.description,
                origin="system",
                occurred_at=occurred_at,
                actor_type=ActorType.HUMAN.value,
                actor_id=person,
            ),
        )
    if agent.status == AgentStatus.DRAFT:
        agent = change_agent_status(
            session,
            AgentStatusChange(
                agent_id=agent.id,
                status=AgentStatus.ACTIVE,
                occurred_at=occurred_at,
                actor_type=ActorType.HUMAN.value,
                actor_id=person,
            ),
        )
    elif agent.status != AgentStatus.ACTIVE:
        raise DemonstrationError(
            f"{participant.display_name} is {agent.status.value} and was not reactivated"
        )
    return agent


def _ensure_assignment(
    session: Session,
    agent: Agent,
    role_key: str,
    person: str,
    occurred_at: datetime,
) -> None:
    role_id = default_role_id(role_key)
    existing = session.scalar(
        select(AgentRoleAssignment.id).where(
            AgentRoleAssignment.agent_id == agent.id,
            AgentRoleAssignment.role_id == role_id,
            AgentRoleAssignment.revoked_at.is_(None),
        )
    )
    if existing is not None:
        return
    assign_role(
        session,
        AssignmentDraft(
            agent_id=agent.id,
            role_id=role_id,
            occurred_at=occurred_at,
            actor_type=ActorType.HUMAN.value,
            actor_id=person,
        ),
    )


def _ensure_profile(
    session: Session,
    agent: Agent,
    person: str,
    occurred_at: datetime,
) -> AgentModelProfile:
    profile = session.scalar(
        select(AgentModelProfile)
        .where(
            AgentModelProfile.agent_id == agent.id,
            AgentModelProfile.profile_key == PROFILE_KEY,
        )
        .order_by(AgentModelProfile.version.desc())
        .limit(1)
    )
    if profile is None:
        profile = create_model_profile(
            session,
            ProfileDraft(
                agent_id=agent.id,
                profile_key=PROFILE_KEY,
                provider_key="mock",
                model_key=MODEL_KEY,
                display_name="Sentience demonstration",
                description=(
                    "MockProvider profile for the PROJECT SENTIENCE demonstration. "
                    "It does not call a language model."
                ),
                configuration={"temperature": 0},
                occurred_at=occurred_at,
                actor_type=ActorType.HUMAN.value,
                actor_id=person,
            ),
        )
    if profile.provider_key != "mock" or profile.model_key != MODEL_KEY:
        raise DemonstrationError("The demonstration profile is not the registered mock profile")
    if profile.status == ProfileStatus.DRAFT:
        profile = change_model_profile_status(
            session,
            ProfileStatusChange(
                profile_id=profile.id,
                status=ProfileStatus.ACTIVE,
                occurred_at=occurred_at,
                actor_type=ActorType.HUMAN.value,
                actor_id=person,
            ),
        )
    elif profile.status != ProfileStatus.ACTIVE:
        raise DemonstrationError(
            "The demonstration profile is not active and was not replaced automatically"
        )
    return profile


def _plan(bound, material: dict) -> dict:
    steps = []
    for index, (participant, agent, profile) in enumerate(bound, start=1):
        steps.append(
            {
                "sequence": index,
                "role_key": participant.role_key,
                "agent_id": str(agent.id),
                "role_id": str(default_role_id(participant.role_key)),
                "model_profile_id": str(profile.id),
                "model_profile_version": profile.version,
                "task": participant.task,
                "input": material,
            }
        )
    return {
        "schema_version": 1,
        "objective": RUN_OBJECTIVE,
        "scope": PLAN_SCOPE,
        "constraints": PLAN_CONSTRAINTS,
        "steps": steps,
    }


def _question(session: Session) -> ResearchQuestion:
    question = session.scalar(
        select(ResearchQuestion)
        .options(joinedload(ResearchQuestion.project).joinedload(ResearchProject.programme))
        .where(ResearchQuestion.slug == QUESTION_SLUG)
    )
    if question is None:
        raise DemonstrationError("The PROJECT SENTIENCE question is not registered")
    return question


def _find_run(session: Session) -> ResearchRun | None:
    runs = session.scalars(select(ResearchRun).where(ResearchRun.correlation_id == SCENARIO_ID)).all()
    if len(runs) > 1:
        raise DemonstrationError("More than one demonstration run uses this scenario id")
    return None if not runs else runs[0]


def _require_run(session: Session) -> ResearchRun:
    run = _find_run(session)
    if run is None:
        raise DemonstrationError("The demonstration has not been prepared")
    return run


def _person(actor_id: str) -> str:
    if not isinstance(actor_id, str) or _ACTOR_ID_PATTERN.fullmatch(actor_id) is None:
        raise DemonstrationError("actor_id must name a person")
    return actor_id


def _decision(value: str) -> ReviewDecision:
    try:
        return parse_review_decision(value)
    except Exception as exc:
        raise DemonstrationError("review decision must be approved, rejected, or inconclusive") from exc


def _require_time(value: datetime) -> None:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise DemonstrationError("occurred_at must be a timezone-aware time")


def clock() -> datetime:
    return datetime.now(UTC)
