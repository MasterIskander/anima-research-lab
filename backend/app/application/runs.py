import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.application.events import list_events, record_event
from app.domain.events import (
    ActorType,
    EventDraft,
    EventRecordError,
    copy_json_object,
    validate_event_input,
)
from app.domain.runs import (
    ReviewDecision,
    RunStatus,
    RunWorkflowError,
    assert_transition,
    is_terminal,
    parse_review_decision,
    transition_event_type,
)
from app.infrastructure.models import ResearchEvent, ResearchQuestion, ResearchRun


@dataclass(frozen=True, slots=True)
class RunDraft:
    question_id: object
    title: object
    objective: object
    created_by_type: object
    occurred_at: object
    created_by_id: object = None
    correlation_id: object = None
    causation_id: object = None


@dataclass(frozen=True, slots=True)
class TransitionDraft:
    run_id: object
    target: object
    actor_type: object
    occurred_at: object
    actor_id: object = None
    causation_id: object = None
    proposed_plan: object = None
    approved_plan: object = None
    result_summary: object = None
    review_decision: object = None
    failure_reason: object = None


def create_run(session: Session, draft: RunDraft) -> ResearchRun:
    """Register one run and append research.run.created. The caller commits."""

    question_id = _uuid(draft.question_id, "question_id")
    if session.get(ResearchQuestion, question_id) is None:
        raise RunWorkflowError("Research question not found")
    run_id = uuid.uuid4()
    event = _event_draft(
        event_type="research.run.created",
        occurred_at=draft.occurred_at,
        actor_type=draft.created_by_type,
        actor_id=draft.created_by_id,
        subject_id=run_id,
        correlation_id=draft.correlation_id,
        causation_id=draft.causation_id,
        payload={"to_status": RunStatus.CREATED.value},
    )
    validated = _validate_event(session, event)
    run = ResearchRun(
        id=run_id,
        question_id=question_id,
        title=_required_text(draft.title, "title", 200),
        objective=_required_text(draft.objective, "objective", 8000),
        status=RunStatus.CREATED,
        created_by_type=validated.actor_type,
        created_by_id=validated.actor_id,
        correlation_id=validated.correlation_id,
    )
    session.add(run)
    session.flush()
    record_event(session, event)
    return run


def transition_run(session: Session, draft: TransitionDraft) -> ResearchRun:
    """Move one run and append its event. The caller commits."""

    run_id = _uuid(draft.run_id, "run_id")
    target = _status(draft.target)
    run = session.scalar(
        select(ResearchRun)
        .where(ResearchRun.id == run_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if run is None:
        raise RunWorkflowError("Research run not found")
    current = run.status
    assert_transition(current, target)
    prepared = _prepare_transition(run, target, draft)
    event = _event_draft(
        event_type=transition_event_type(target),
        occurred_at=prepared.occurred_at,
        actor_type=draft.actor_type,
        actor_id=draft.actor_id,
        subject_id=run.id,
        correlation_id=run.correlation_id,
        causation_id=draft.causation_id,
        payload=_transition_payload(current, target, prepared),
    )
    _validate_event(session, event)
    if prepared.proposed_plan is not None:
        run.proposed_plan = prepared.proposed_plan
    if prepared.approved_plan is not None:
        run.approved_plan = prepared.approved_plan
    if prepared.result_summary is not None:
        run.result_summary = prepared.result_summary
    if prepared.failure_reason is not None:
        run.failure_reason = prepared.failure_reason
    run.status = target
    if target == RunStatus.RUNNING and run.started_at is None:
        run.started_at = prepared.occurred_at
    if is_terminal(target) and run.completed_at is None:
        run.completed_at = prepared.occurred_at
    record_event(session, event)
    return run


def get_run(session: Session, run_id: uuid.UUID) -> ResearchRun | None:
    statement = (
        select(ResearchRun)
        .options(joinedload(ResearchRun.question))
        .where(ResearchRun.id == run_id)
    )
    return session.scalars(statement).unique().one_or_none()


def list_runs(
    session: Session,
    *,
    question_id: uuid.UUID | None = None,
    status: RunStatus | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> Sequence[ResearchRun]:
    statement = select(ResearchRun).options(joinedload(ResearchRun.question))
    if question_id is not None:
        statement = statement.where(ResearchRun.question_id == question_id)
    if status is not None:
        statement = statement.where(ResearchRun.status == status)
    statement = statement.order_by(ResearchRun.created_at, ResearchRun.id)
    statement = statement.offset(offset)
    if limit is not None:
        statement = statement.limit(limit)
    return session.scalars(statement).unique().all()


def list_events_for_run(
    session: Session,
    run_id: uuid.UUID,
    *,
    limit: int | None = None,
    offset: int = 0,
) -> Sequence[ResearchEvent] | None:
    if session.get(ResearchRun, run_id) is None:
        return None
    return list_events(
        session,
        subject_type="research_run",
        subject_id=run_id,
        limit=limit,
        offset=offset,
    )


@dataclass(frozen=True, slots=True)
class _PreparedTransition:
    occurred_at: datetime
    proposed_plan: dict | None = None
    approved_plan: dict | None = None
    result_summary: dict | None = None
    failure_reason: str | None = None
    review_decision: str | None = None
    reviewer_id: str | None = None


def _prepare_transition(
    run: ResearchRun,
    target: RunStatus,
    draft: TransitionDraft,
) -> _PreparedTransition:
    proposed_plan = None
    approved_plan = None
    result_summary = None
    failure_reason = None
    review_decision = None
    reviewer_id = None
    if target == RunStatus.PLAN_PROPOSED:
        proposed_plan = _non_empty_object(draft.proposed_plan, "A proposed plan")
    elif target == RunStatus.PLAN_APPROVED:
        approved_plan = _non_empty_object(draft.approved_plan, "An approved plan")
    elif target == RunStatus.RUNNING:
        if not run.approved_plan:
            raise RunWorkflowError("A run cannot start before a plan is approved")
    elif target == RunStatus.COMPLETED:
        reviewer_id = _require_human_reviewer(draft)
        review_decision = parse_review_decision(draft.review_decision)
        result_summary = _completed_summary(draft.result_summary, review_decision)
    elif target in {RunStatus.FAILED, RunStatus.CANCELLED, RunStatus.BUDGET_EXHAUSTED}:
        failure_reason = _required_text(draft.failure_reason, "failure_reason", 2000)
    return _PreparedTransition(
        occurred_at=_event_time(draft.occurred_at, draft.actor_type, draft.actor_id),
        proposed_plan=proposed_plan,
        approved_plan=approved_plan,
        result_summary=result_summary,
        failure_reason=failure_reason,
        review_decision=None if review_decision is None else review_decision.value,
        reviewer_id=reviewer_id,
    )


def _completed_summary(value: object, decision: ReviewDecision) -> dict:
    summary = _non_empty_object(value, "A result summary")
    existing = summary.get("review_decision")
    if existing is not None and parse_review_decision(existing) != decision:
        raise RunWorkflowError("The review decision conflicts with the result summary")
    summary["review_decision"] = decision.value
    return summary


def _transition_payload(
    current: RunStatus,
    target: RunStatus,
    prepared: _PreparedTransition,
) -> dict:
    payload: dict = {"from_status": current.value, "to_status": target.value}
    if prepared.failure_reason is not None:
        payload["failure_reason"] = prepared.failure_reason
    if prepared.review_decision is not None:
        payload["review_decision"] = prepared.review_decision
    if prepared.reviewer_id is not None:
        payload["reviewer_id"] = prepared.reviewer_id
    return payload


def _event_draft(
    *,
    event_type: str,
    occurred_at: object,
    actor_type: object,
    actor_id: object,
    subject_id: uuid.UUID,
    correlation_id: object,
    causation_id: object,
    payload: dict,
) -> EventDraft:
    return EventDraft(
        event_type=event_type,
        schema_version=1,
        occurred_at=occurred_at,
        actor_type=actor_type,
        actor_id=actor_id,
        subject_type="research_run",
        subject_id=subject_id,
        correlation_id=correlation_id,
        causation_id=causation_id,
        payload=payload,
    )


def _validate_event(session: Session, draft: EventDraft):
    try:
        validated = validate_event_input(draft)
    except EventRecordError as exc:
        raise RunWorkflowError(str(exc)) from exc
    if (
        validated.causation_id is not None
        and session.get(ResearchEvent, validated.causation_id) is None
    ):
        raise RunWorkflowError("The causation reference does not exist")
    return validated


def _event_time(occurred_at: object, actor_type: object, actor_id: object) -> datetime:
    """Validate the supplied time through the event contract without inventing one."""

    try:
        from app.domain.events import validate_event_input

        validated = validate_event_input(
            EventDraft(
                event_type="research.run.created",
                schema_version=1,
                occurred_at=occurred_at,
                actor_type=actor_type,
                actor_id=actor_id,
                subject_type="research_run",
                payload={},
            )
        )
    except EventRecordError as exc:
        raise RunWorkflowError(str(exc)) from exc
    return validated.occurred_at


def _require_human_reviewer(draft: TransitionDraft) -> str:
    actor_type = draft.actor_type
    if isinstance(actor_type, str):
        try:
            actor_type = ActorType(actor_type)
        except ValueError:
            actor_type = None
    if actor_type != ActorType.HUMAN:
        raise RunWorkflowError("Completion requires a human reviewer")
    if (
        not isinstance(draft.actor_id, str)
        or draft.actor_id == ""
        or draft.actor_id.strip() != draft.actor_id
        or len(draft.actor_id) > 200
    ):
        raise RunWorkflowError("Completion requires a reviewer id")
    return draft.actor_id


def _non_empty_object(value: object, label: str) -> dict:
    if not isinstance(value, dict) or len(value) == 0:
        raise RunWorkflowError(f"{label} must be a non-empty JSON object")
    try:
        copied = copy_json_object(value)
    except EventRecordError as exc:
        raise RunWorkflowError(str(exc)) from exc
    if len(copied) == 0:
        raise RunWorkflowError(f"{label} must be a non-empty JSON object")
    return copied


def _required_text(value: object, field: str, limit: int) -> str:
    if not isinstance(value, str) or value == "" or value.strip() != value:
        raise RunWorkflowError(f"{field} must be a non-empty string")
    if len(value) > limit:
        raise RunWorkflowError(f"{field} must be a non-empty string")
    return value


def _uuid(value: object, field: str) -> uuid.UUID:
    if not isinstance(value, uuid.UUID):
        raise RunWorkflowError(f"{field} must be a UUID")
    return value


def _status(value: object) -> RunStatus:
    if isinstance(value, RunStatus):
        return value
    if isinstance(value, str):
        try:
            return RunStatus(value)
        except ValueError:
            raise RunWorkflowError("The workflow status is not recognized") from None
    raise RunWorkflowError("The workflow status is not recognized")
