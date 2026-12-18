import uuid
from dataclasses import dataclass

from app.domain.events import EventRecordError, copy_json_object


class RuntimeExecutionError(ValueError):
    """The research runtime refused or stopped an execution."""


OUTPUT_SCHEMA_VERSION = 1
PLAN_SCHEMA_VERSION = 1

ROLE_ORDER = ("explorer", "analyst", "critic", "synthesizer")

PHASE_BY_ROLE = {
    "explorer": "exploration",
    "analyst": "analysis",
    "critic": "critique",
    "synthesizer": "synthesis",
}


@dataclass(frozen=True, slots=True)
class PlanStep:
    sequence: int
    role_key: str
    phase: str
    agent_id: uuid.UUID
    role_id: uuid.UUID
    model_profile_id: uuid.UUID
    model_profile_version: int
    task: str
    research_input: dict
    simulation_fault: str | None


@dataclass(frozen=True, slots=True)
class ApprovedPlan:
    schema_version: int
    objective: str
    scope: str
    constraints: str
    steps: tuple[PlanStep, ...]


def parse_approved_plan(value: object) -> ApprovedPlan:
    """Read an approved plan without changing it."""

    try:
        document = copy_json_object(value)
    except EventRecordError as exc:
        raise RuntimeExecutionError(str(exc)) from exc
    if document.get("schema_version") != PLAN_SCHEMA_VERSION:
        raise RuntimeExecutionError("approved_plan schema_version is not supported")
    objective = _text(document.get("objective"), "objective")
    scope = _text(document.get("scope"), "scope")
    constraints = _text(document.get("constraints"), "constraints")
    raw_steps = document.get("steps")
    if not isinstance(raw_steps, list) or not raw_steps:
        raise RuntimeExecutionError("approved_plan steps must be a non-empty array")
    steps = tuple(_parse_step(item) for item in raw_steps)
    sequences = [step.sequence for step in steps]
    if len(sequences) != len(set(sequences)):
        raise RuntimeExecutionError("approved_plan step sequence must be unique")
    ordered = tuple(sorted(steps, key=lambda step: step.sequence))
    _require_role_order(ordered)
    return ApprovedPlan(
        schema_version=PLAN_SCHEMA_VERSION,
        objective=objective,
        scope=scope,
        constraints=constraints,
        steps=ordered,
    )


def agent_result_schema(role_key: str) -> dict:
    counter_min = 1 if role_key in {"critic", "synthesizer"} else 0
    counter_max = 1 if role_key in {"critic", "synthesizer"} else 0
    return {
        "type": "object",
        "additionalProperties": False,
        "required": [
            "schema_version",
            "summary",
            "findings",
            "uncertainties",
            "limitations",
            "counterarguments",
            "source_references",
            "recommendations",
            "simulation",
        ],
        "properties": {
            "schema_version": {"const": OUTPUT_SCHEMA_VERSION},
            "summary": {"type": "string", "minLength": 1, "maxLength": 400},
            "findings": {
                "type": "array",
                "minItems": 1,
                "maxItems": 1,
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["statement"],
                    "properties": {
                        "statement": {"type": "string", "minLength": 1, "maxLength": 400},
                    },
                },
            },
            "uncertainties": {
                "type": "array",
                "minItems": 1,
                "maxItems": 1,
                "items": {"type": "string", "minLength": 1, "maxLength": 400},
            },
            "limitations": {
                "type": "array",
                "minItems": 1,
                "maxItems": 1,
                "items": {"type": "string", "minLength": 1, "maxLength": 400},
            },
            "counterarguments": {
                "type": "array",
                "minItems": counter_min,
                "maxItems": counter_max,
                "items": {"type": "string", "minLength": 1, "maxLength": 400},
            },
            "source_references": {"type": "array", "maxItems": 0},
            "recommendations": {
                "type": "array",
                "minItems": 0,
                "maxItems": 1,
                "items": {"type": "string", "minLength": 1, "maxLength": 400},
            },
            "simulation": {"const": True},
        },
    }


def _parse_step(value: object) -> PlanStep:
    if not isinstance(value, dict):
        raise RuntimeExecutionError("approved_plan step must be an object")
    try:
        copy_json_object(value)
    except EventRecordError as exc:
        raise RuntimeExecutionError(str(exc)) from exc
    sequence = value.get("sequence")
    if isinstance(sequence, bool) or not isinstance(sequence, int) or sequence < 1:
        raise RuntimeExecutionError("approved_plan step sequence must be a positive integer")
    role_key = value.get("role_key")
    if role_key not in PHASE_BY_ROLE:
        raise RuntimeExecutionError("approved_plan step role is not part of this runtime cycle")
    raw_input = value.get("input")
    if not isinstance(raw_input, dict):
        raise RuntimeExecutionError("approved_plan step input must be an object")
    try:
        research_input = copy_json_object(
            {key: item for key, item in raw_input.items() if key != "simulation_control"}
        )
    except EventRecordError as exc:
        raise RuntimeExecutionError(str(exc)) from exc
    fault = raw_input.get("simulation_control")
    simulation_fault = None
    if fault is not None:
        if not isinstance(fault, dict) or set(fault) != {"simulation_fault"}:
            raise RuntimeExecutionError("simulation_control is not valid")
        code = fault.get("simulation_fault")
        if not isinstance(code, str) or code == "":
            raise RuntimeExecutionError("simulation_control is not valid")
        simulation_fault = code
    return PlanStep(
        sequence=sequence,
        role_key=role_key,
        phase=PHASE_BY_ROLE[role_key],
        agent_id=_uuid(value.get("agent_id"), "agent_id"),
        role_id=_uuid(value.get("role_id"), "role_id"),
        model_profile_id=_uuid(value.get("model_profile_id"), "model_profile_id"),
        model_profile_version=_positive(value.get("model_profile_version"), "model_profile_version"),
        task=_text(value.get("task"), "task"),
        research_input=research_input,
        simulation_fault=simulation_fault,
    )


def _require_role_order(steps: tuple[PlanStep, ...]) -> None:
    seen = [step.role_key for step in steps]
    if any(role not in seen for role in ROLE_ORDER):
        raise RuntimeExecutionError("approved_plan must include explorer, analyst, critic, and synthesizer")
    ranks = [ROLE_ORDER.index(step.role_key) for step in steps]
    if ranks != sorted(ranks):
        raise RuntimeExecutionError("approved_plan steps must follow explorer, analyst, critic, synthesizer")


def _text(value: object, field: str) -> str:
    if not isinstance(value, str) or value.strip() == "" or value.strip() != value:
        raise RuntimeExecutionError(f"approved_plan {field} must be a non-empty string")
    return value


def _positive(value: object, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise RuntimeExecutionError(f"approved_plan {field} must be a positive integer")
    return value


def _uuid(value: object, field: str) -> uuid.UUID:
    if isinstance(value, uuid.UUID):
        return value
    if isinstance(value, str):
        try:
            return uuid.UUID(value)
        except ValueError:
            pass
    raise RuntimeExecutionError(f"approved_plan {field} must be a UUID")
