"""Read-only provenance for one research run.

The report is assembled from stored records. It does not write, and it does not
infer a link that those records do not contain.
"""

import uuid

from sqlalchemy.orm import Session

from app.application.runs import get_run, list_events_for_run
from app.application.runtime import list_run_steps
from app.infrastructure.models import ResearchRunStep


NOTICE = (
    "A provenance chain shows where a statement was recorded. "
    "It does not establish that the conclusion is true."
)

_KIND_BY_ROLE = {
    "explorer": "AGENT_ARGUMENT",
    "analyst": "INTERPRETATION",
    "critic": "CRITIQUE",
    "synthesizer": "INTERPRETATION",
}
_SOURCE_FIELDS = ("id", "title", "locator", "retrieved_at")
_SYNTHESIS_REASON = "No explicit synthesis reference recorded."


def build_provenance(session: Session, run_id: uuid.UUID) -> dict | None:
    run = get_run(session, run_id)
    if run is None:
        return None
    steps = list_run_steps(session, run_id) or []
    events = list_events_for_run(session, run_id) or []
    plan, plan_source = _plan(run)
    gaps: list[str] = []
    if plan is None:
        gaps.append("No approved plan is recorded.")

    question = {
        "id": str(run.question.id),
        "slug": run.question.slug,
        "title": run.question.title,
        "status": "recorded",
    }

    positions, scenario = _positions(plan, plan_source, gaps)
    sources = _sources(steps, run.result_summary)
    if sources["status"] == "no_external_sources":
        gaps.append("No external sources are recorded.")
    elif sources["status"] == "not_recorded":
        gaps.append("Source references are not recorded.")
    elif sources["status"] == "invalid":
        gaps.append("Source references are not valid.")

    arguments = []
    critique = []
    unclassified = []
    synthesis = None
    step_sequences = {str(step.id): step.sequence for step in steps}
    for step in steps:
        origin = _origin(step, scenario)
        output = step.output_payload if isinstance(step.output_payload, dict) else None
        prior_ids, prior_status = _prior_step_ids(step, step_sequences)
        if output is None:
            gaps.append(f"Step {step.sequence} has no stored result.")
            continue
        kind = _KIND_BY_ROLE.get(step.role_key, "UNCLASSIFIED")
        if kind == "UNCLASSIFIED":
            gaps.append(f"Step {step.sequence} has an unclassified role.")
        summary = output.get("summary")
        if isinstance(summary, str) and summary:
            item = _statement(
                f"{step.id}:summary",
                kind,
                summary,
                origin,
                prior_ids,
                prior_status,
                _position_keys(step),
            )
            if kind == "UNCLASSIFIED":
                unclassified.append(item)
            elif step.role_key == "critic":
                critique.append(item)
            elif step.role_key == "synthesizer":
                source_status, source_items = _normalize_references(output.get("source_references"))
                synthesis = {
                    "id": item["id"],
                    "kind": "INTERPRETATION",
                    "text": summary,
                    "origin": origin,
                    "based_on_step_ids": prior_ids,
                    "based_on_status": prior_status,
                    "source_references": source_items if source_status == "recorded" else [],
                    "findings": [],
                }
            else:
                arguments.append(item)
        for index, finding in enumerate(_findings(output.get("findings"))):
            item = _statement(
                f"{step.id}:finding:{index}",
                kind,
                finding,
                origin,
                prior_ids,
                prior_status,
                _position_keys(step),
            )
            if kind == "UNCLASSIFIED":
                unclassified.append(item)
            elif step.role_key == "critic":
                critique.append(item)
            elif step.role_key == "synthesizer" and synthesis is not None:
                synthesis["findings"].append(item)
            else:
                arguments.append(item)
        if step.role_key == "critic":
            for index, text in enumerate(_string_list(output.get("counterarguments"))):
                critique.append(
                    _statement(
                        f"{step.id}:counterargument:{index}",
                        "CRITIQUE",
                        text,
                        origin,
                        prior_ids,
                        prior_status,
                        _position_keys(step),
                    )
                )
            for index, text in enumerate(_string_list(output.get("limitations"))):
                critique.append(
                    _statement(
                        f"{step.id}:limitation:{index}",
                        "CRITIQUE",
                        text,
                        origin,
                        prior_ids,
                        prior_status,
                        _position_keys(step),
                    )
                )

    if not steps:
        gaps.append("No runtime steps are recorded.")
    if synthesis is None:
        gaps.append("No synthesis result is recorded.")
    elif synthesis["based_on_status"] != "recorded":
        gaps.append("The synthesis input does not record which earlier steps it received.")

    conclusion = _conclusion(run, steps, synthesis, gaps)
    decision = _decision(run, events, gaps)
    if not positions:
        gaps.append("No competing positions are recorded on the plan.")

    return {
        "run_id": str(run.id),
        "status": run.status.value,
        "question": question,
        "sources": sources,
        "scenario": scenario,
        "positions": positions,
        "arguments": arguments,
        "critique": critique,
        "unclassified": unclassified,
        "synthesis": synthesis,
        "conclusion": conclusion,
        "human_decision": decision,
        "gaps": gaps,
        "notice": NOTICE,
    }


def _plan(run) -> tuple[dict | None, str | None]:
    if isinstance(run.approved_plan, dict) and run.approved_plan:
        return run.approved_plan, "approved_plan"
    return None, None


def _positions(plan: dict | None, plan_source: str | None, gaps: list[str]) -> tuple[list[dict], dict | None]:
    if plan is None:
        return [], None
    steps = plan.get("steps")
    if not isinstance(steps, list) or not steps or not isinstance(steps[0], dict):
        return [], None
    raw_input = steps[0].get("input")
    if not isinstance(raw_input, dict):
        return [], None
    scenario_id = raw_input.get("scenario_id")
    scenario_version = raw_input.get("scenario_version")
    scenario = None
    if isinstance(scenario_id, str) and isinstance(scenario_version, int):
        scenario = {
            "scenario_id": scenario_id,
            "scenario_version": scenario_version,
            "recorded_on": plan_source,
            "kind": "SCENARIO_ASSUMPTION",
        }
    raw_positions = raw_input.get("positions")
    if not isinstance(raw_positions, list):
        return [], scenario
    positions = []
    for item in raw_positions:
        if not isinstance(item, dict):
            continue
        key = item.get("key")
        title = item.get("title")
        statement = item.get("statement")
        limit = item.get("limit")
        if not all(isinstance(value, str) and value for value in (key, title, statement, limit)):
            gaps.append("A recorded position is missing a required field.")
            continue
        prefix = scenario_id if isinstance(scenario_id, str) else "plan"
        positions.append(
            {
                "id": f"{prefix}:position:{key}",
                "kind": "SCENARIO_ASSUMPTION",
                "key": key,
                "title": title,
                "statement": statement,
                "limit": limit,
                "scenario_id": scenario_id if isinstance(scenario_id, str) else None,
                "scenario_version": scenario_version if isinstance(scenario_version, int) else None,
                "recorded_on": plan_source,
            }
        )
    return positions, scenario


def _sources(steps: list[ResearchRunStep], summary: object) -> dict:
    statuses: list[str] = []
    items: list[dict] = []
    for step in steps:
        output = step.output_payload if isinstance(step.output_payload, dict) else {}
        status, refs = _normalize_references(
            output.get("source_references") if "source_references" in output else None
        )
        statuses.append(status)
        items.extend(refs)
    if isinstance(summary, dict):
        status, refs = _normalize_references(
            summary.get("source_references") if "source_references" in summary else None
        )
        statuses.append(status)
        items.extend(refs)
    elif summary is not None:
        statuses.append("invalid")
    if not statuses:
        return {"status": "not_recorded", "items": []}
    if "invalid" in statuses:
        return {"status": "invalid", "items": []}
    if items:
        return {"status": "recorded", "items": items}
    if all(status == "no_external_sources" for status in statuses):
        return {"status": "no_external_sources", "items": []}
    return {"status": "not_recorded", "items": []}


def _normalize_references(value: object) -> tuple[str, list[dict]]:
    if value is None:
        return "not_recorded", []
    if not isinstance(value, list):
        return "invalid", []
    if value == []:
        return "no_external_sources", []
    items = []
    for ref in value:
        safe = _safe_reference(ref)
        if safe is None:
            return "invalid", []
        items.append(safe)
    return "recorded", items


def _safe_reference(value: object) -> dict | None:
    if not isinstance(value, dict):
        return None
    safe = {}
    for key in _SOURCE_FIELDS:
        if key not in value or value[key] is None:
            continue
        item = value[key]
        if not isinstance(item, str) or item == "":
            return None
        safe[key] = item
    if not safe:
        return None
    return safe


def _origin(step: ResearchRunStep, scenario: dict | None) -> dict:
    version = None
    if isinstance(step.execution_metadata, dict):
        raw = step.execution_metadata.get("scenario_version")
        if isinstance(raw, int):
            version = raw
    if version is None and scenario is not None:
        version = scenario.get("scenario_version")
    return {
        "step_id": str(step.id),
        "sequence": step.sequence,
        "role_key": step.role_key,
        "agent_id": str(step.agent_id),
        "agent_slug": step.agent.slug,
        "agent_name": step.agent.display_name,
        "role_version": step.role_version,
        "model_profile_id": str(step.model_profile_id),
        "model_profile_version": step.model_profile_version,
        "provider_key": step.provider_key,
        "model_key": step.model_key,
        "scenario_version": version,
    }


def _prior_step_ids(step: ResearchRunStep, sequences: dict[str, int]) -> tuple[list[str], str]:
    payload = step.input_payload if isinstance(step.input_payload, dict) else {}
    prior = payload.get("prior_steps")
    if not isinstance(prior, list):
        return [], "not_established"
    ids = []
    for item in prior:
        if not isinstance(item, dict):
            return [], "not_established"
        step_id = item.get("step_id")
        sequence = sequences.get(step_id) if isinstance(step_id, str) else None
        if sequence is None or sequence >= step.sequence:
            return [], "not_established"
        ids.append(step_id)
    return ids, "recorded"


def _position_keys(step: ResearchRunStep) -> list[str]:
    payload = step.input_payload if isinstance(step.input_payload, dict) else {}
    raw_input = payload.get("input")
    if not isinstance(raw_input, dict) or not isinstance(raw_input.get("positions"), list):
        return []
    keys = []
    for item in raw_input["positions"]:
        if isinstance(item, dict) and isinstance(item.get("key"), str):
            keys.append(item["key"])
    return keys


def _statement(
    item_id: str,
    kind: str,
    text: str,
    origin: dict,
    prior_ids: list[str],
    prior_status: str,
    position_keys: list[str],
) -> dict:
    return {
        "id": item_id,
        "kind": kind,
        "text": text,
        "origin": origin,
        "input_position_keys": position_keys,
        "supports_position": None,
        "supports_position_status": "not_established",
        "based_on_step_ids": prior_ids,
        "based_on_status": prior_status if prior_ids or prior_status == "recorded" else "not_established",
        "target_argument_id": None,
        "target_status": "not_established",
    }


def _conclusion(run, steps: list[ResearchRunStep], synthesis: dict | None, gaps: list[str]) -> dict | None:
    summary = run.result_summary if isinstance(run.result_summary, dict) else None
    if summary is None or not isinstance(summary.get("summary"), str):
        gaps.append("No run conclusion is recorded.")
        return None
    synthesis_step_id = _explicit_synthesis_step_id(summary, steps)
    linked = (
        synthesis_step_id is not None
        and synthesis is not None
        and synthesis["origin"]["step_id"] == synthesis_step_id
    )
    if not linked:
        gaps.append(_SYNTHESIS_REASON)
    counters = []
    raw_counters = summary.get("counterarguments")
    if isinstance(raw_counters, list):
        for item in raw_counters:
            if isinstance(item, dict) and isinstance(item.get("text"), str):
                counters.append(
                    {
                        "text": item["text"],
                        "step_id": item.get("step_id") if isinstance(item.get("step_id"), str) else None,
                    }
                )
    return {
        "kind": "INTERPRETATION",
        "text": summary["summary"],
        "synthesis_id": None if not linked else synthesis["id"],
        "synthesis_status": "recorded" if linked else "not_established",
        "synthesis_reason": None if linked else _SYNTHESIS_REASON,
        "counterarguments": counters,
        "source_status": _normalize_references(
            summary.get("source_references") if "source_references" in summary else None
        )[0],
    }


def _explicit_synthesis_step_id(summary: dict, steps: list[ResearchRunStep]) -> str | None:
    findings = summary.get("findings")
    if not isinstance(findings, list):
        return None
    found = []
    for item in findings:
        if not isinstance(item, dict) or item.get("role_key") != "synthesizer":
            continue
        step_id = item.get("step_id")
        if not isinstance(step_id, str) or step_id == "":
            return None
        found.append(step_id)
    if len(found) != 1:
        return None
    step = next((item for item in steps if str(item.id) == found[0]), None)
    if step is None or step.role_key != "synthesizer":
        return None
    return found[0]


def _decision(run, events, gaps: list[str]) -> dict | None:
    summary = run.result_summary if isinstance(run.result_summary, dict) else None
    decision = None if summary is None else summary.get("review_decision")
    completed = [event for event in events if event.event_type == "research.run.completed"]
    if not isinstance(decision, str):
        gaps.append("No human decision is recorded.")
        return None
    if len(completed) != 1:
        gaps.append("The human decision is not tied to exactly one completion event.")
        return _unestablished_decision(decision)
    event = completed[0]
    reviewer = _recorded_reviewer(event, decision)
    if reviewer is None:
        gaps.append("The completion event is not a recorded human review.")
        return _unestablished_decision(decision, event_id=str(event.id))
    return {
        "kind": "HUMAN_DECISION",
        "decision": decision,
        "reviewer_id": reviewer,
        "reviewer_id_kind": "stored_actor_id",
        "identity_verified": False,
        "event_id": str(event.id),
        "status": "recorded",
    }


def _unestablished_decision(decision: str, event_id: str | None = None) -> dict:
    return {
        "kind": "HUMAN_DECISION",
        "decision": decision,
        "reviewer_id": None,
        "reviewer_id_kind": None,
        "identity_verified": False,
        "event_id": event_id,
        "status": "not_established",
    }


def _recorded_reviewer(event, decision: str) -> str | None:
    actor_type = event.actor_type.value if hasattr(event.actor_type, "value") else event.actor_type
    payload = event.payload if isinstance(event.payload, dict) else None
    if actor_type != "human" or payload is None:
        return None
    if payload.get("to_status") != "completed" or payload.get("review_decision") != decision:
        return None
    reviewer = payload.get("reviewer_id")
    if isinstance(reviewer, str) and reviewer:
        if event.actor_id not in {None, reviewer}:
            return None
        return reviewer
    if isinstance(event.actor_id, str) and event.actor_id:
        return event.actor_id
    return None


def _findings(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    texts = []
    for item in value:
        if isinstance(item, dict) and isinstance(item.get("statement"), str):
            texts.append(item["statement"])
    return texts


def _string_list(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str)]
