from enum import StrEnum


class RunStatus(StrEnum):
    CREATED = "created"
    PLAN_PROPOSED = "plan_proposed"
    PLAN_APPROVED = "plan_approved"
    RUNNING = "running"
    CRITIQUE = "critique"
    SYNTHESIS = "synthesis"
    REVIEW_REQUIRED = "review_required"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    BUDGET_EXHAUSTED = "budget_exhausted"


class ReviewDecision(StrEnum):
    APPROVED = "approved"
    REJECTED = "rejected"
    INCONCLUSIVE = "inconclusive"


class RunWorkflowError(ValueError):
    """The requested run transition is not allowed."""


TERMINAL_RUN_STATUSES = frozenset(
    {
        RunStatus.COMPLETED,
        RunStatus.FAILED,
        RunStatus.CANCELLED,
        RunStatus.BUDGET_EXHAUSTED,
    }
)

_FORWARD = {
    RunStatus.CREATED: RunStatus.PLAN_PROPOSED,
    RunStatus.PLAN_PROPOSED: RunStatus.PLAN_APPROVED,
    RunStatus.PLAN_APPROVED: RunStatus.RUNNING,
    RunStatus.RUNNING: RunStatus.CRITIQUE,
    RunStatus.CRITIQUE: RunStatus.SYNTHESIS,
    RunStatus.SYNTHESIS: RunStatus.REVIEW_REQUIRED,
    RunStatus.REVIEW_REQUIRED: RunStatus.COMPLETED,
}

_EVENT_TYPES = {
    RunStatus.PLAN_PROPOSED: "research.run.plan_proposed",
    RunStatus.PLAN_APPROVED: "research.run.plan_approved",
    RunStatus.RUNNING: "research.run.started",
    RunStatus.CRITIQUE: "research.run.critique_started",
    RunStatus.SYNTHESIS: "research.run.synthesis_started",
    RunStatus.REVIEW_REQUIRED: "research.run.review_required",
    RunStatus.COMPLETED: "research.run.completed",
    RunStatus.FAILED: "research.run.failed",
    RunStatus.CANCELLED: "research.run.cancelled",
    RunStatus.BUDGET_EXHAUSTED: "research.run.budget_exhausted",
}


def is_terminal(status: RunStatus) -> bool:
    return status in TERMINAL_RUN_STATUSES


def assert_transition(current: RunStatus, target: RunStatus) -> None:
    if is_terminal(current):
        raise RunWorkflowError(f"A run in status {current.value} cannot transition further")
    if target in {RunStatus.FAILED, RunStatus.CANCELLED}:
        return
    if target == RunStatus.BUDGET_EXHAUSTED:
        if current != RunStatus.RUNNING:
            raise RunWorkflowError(
                "Only a running research run can transition to budget_exhausted"
            )
        return
    if _FORWARD.get(current) != target:
        raise RunWorkflowError(
            f"A run in status {current.value} cannot transition to {target.value}"
        )


def transition_event_type(target: RunStatus) -> str:
    try:
        return _EVENT_TYPES[target]
    except KeyError as exc:
        raise RunWorkflowError(f"A run in status {target.value} has no transition event") from exc


def parse_review_decision(value: object) -> ReviewDecision:
    if isinstance(value, ReviewDecision):
        return value
    if isinstance(value, str):
        try:
            return ReviewDecision(value)
        except ValueError:
            pass
    raise RunWorkflowError("review_decision must be approved, rejected, or inconclusive")
