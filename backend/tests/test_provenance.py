from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.application.runs import RunDraft, TransitionDraft, create_run, transition_run
from app.demonstration.scenario import CRITIC_COUNTERARGUMENT
from app.demonstration.service import (
    approve_demonstration,
    execute_demonstration,
    prepare_demonstration,
    review_demonstration,
)
from app.domain.runs import RunStatus
from app.infrastructure.models import (
    ResearchClaim,
    ResearchEvidence,
    ResearchHypothesis,
    ResearchQuestion,
    ResearchRunStep,
)


WHEN = datetime(2026, 8, 6, 9, 0, tzinfo=UTC)
LATER = datetime(2026, 8, 6, 12, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def isolated_provenance(session: Session) -> Iterator[None]:
    session.rollback()
    session.execute(text("DELETE FROM research_run_steps"))
    session.execute(text("DELETE FROM research_runs"))
    session.execute(text("DELETE FROM agent_role_assignments"))
    session.execute(text("DELETE FROM agent_model_profiles"))
    session.execute(text("DELETE FROM agents"))
    session.execute(text("TRUNCATE TABLE research_events"))
    session.commit()
    yield


def _completed_cycle(session: Session):
    prepare_demonstration(session, actor_id="ada", occurred_at=WHEN)
    approve_demonstration(session, actor_id="ada", occurred_at=WHEN)
    finished = execute_demonstration(session)
    return review_demonstration(
        session,
        actor_id="ada",
        decision="inconclusive",
        occurred_at=LATER,
    ) or finished


def test_provenance_follows_the_stored_cycle(session: Session, client):
    hypotheses = session.scalar(select(func.count()).select_from(ResearchHypothesis))
    claims = session.scalar(select(func.count()).select_from(ResearchClaim))
    evidence = session.scalar(select(func.count()).select_from(ResearchEvidence))
    run = _completed_cycle(session)
    steps = session.scalars(
        select(ResearchRunStep).where(ResearchRunStep.run_id == run.id).order_by(ResearchRunStep.sequence)
    ).all()
    before = [(step.id, step.output_payload, step.input_payload) for step in steps]
    plan_before = run.approved_plan
    summary_before = dict(run.result_summary)

    response = client.get(f"/api/v1/runs/{run.id}/provenance")
    assert response.status_code == 200
    report = response.json()
    assert report["question"]["slug"] == "operational-evidence-criteria"
    assert [item["key"] for item in report["positions"]] == ["a", "b"]
    assert all(item["kind"] == "SCENARIO_ASSUMPTION" for item in report["positions"])
    assert report["scenario"]["scenario_version"] == 1
    assert report["sources"] == {"status": "no_external_sources", "items": []}

    explorer = next(step for step in steps if step.role_key == "explorer")
    analyst = next(step for step in steps if step.role_key == "analyst")
    critic = next(step for step in steps if step.role_key == "critic")
    synthesizer = next(step for step in steps if step.role_key == "synthesizer")

    explorer_argument = next(item for item in report["arguments"] if item["origin"]["step_id"] == str(explorer.id))
    assert explorer_argument["kind"] == "AGENT_ARGUMENT"
    assert explorer_argument["input_position_keys"] == ["a", "b"]
    assert explorer_argument["supports_position"] is None
    assert explorer_argument["supports_position_status"] == "not_established"
    assert explorer_argument["origin"]["agent_slug"] == "sentience-explorer"
    assert explorer_argument["origin"]["model_profile_version"] == 1
    assert explorer_argument["origin"]["provider_key"] == "mock"

    analyst_item = next(item for item in report["arguments"] if item["origin"]["step_id"] == str(analyst.id))
    assert analyst_item["kind"] == "INTERPRETATION"
    assert str(explorer.id) in analyst_item["based_on_step_ids"]

    counter = next(item for item in report["critique"] if item["text"] == CRITIC_COUNTERARGUMENT)
    assert counter["kind"] == "CRITIQUE"
    assert counter["origin"]["step_id"] == str(critic.id)
    assert str(explorer.id) in counter["based_on_step_ids"]
    assert str(analyst.id) in counter["based_on_step_ids"]
    assert counter["target_argument_id"] is None
    assert counter["target_status"] == "not_established"

    assert report["synthesis"]["origin"]["step_id"] == str(synthesizer.id)
    assert str(critic.id) in report["synthesis"]["based_on_step_ids"]
    assert report["conclusion"]["text"] == synthesizer.output_payload["summary"]
    assert report["conclusion"]["synthesis_status"] == "recorded"
    assert report["conclusion"]["counterarguments"][0]["text"] == CRITIC_COUNTERARGUMENT
    assert report["conclusion"]["counterarguments"][0]["step_id"] == str(critic.id)
    assert report["human_decision"]["decision"] == "inconclusive"
    assert report["human_decision"]["reviewer_id"] == "ada"
    assert report["human_decision"]["reviewer_id_kind"] == "stored_actor_id"
    assert report["human_decision"]["identity_verified"] is False
    assert report["human_decision"]["kind"] == "HUMAN_DECISION"
    assert report["conclusion"]["synthesis_reason"] is None
    assert report["unclassified"] == []
    assert "does not establish" in report["notice"]

    body = str(report)
    assert "Simulated research role" not in body
    assert "system_instruction" not in body
    assert "chain-of-thought" not in body
    assert client.post(f"/api/v1/runs/{run.id}/provenance").status_code == 405

    session.expire_all()
    stored = session.scalars(
        select(ResearchRunStep).where(ResearchRunStep.run_id == run.id).order_by(ResearchRunStep.sequence)
    ).all()
    assert [(step.id, step.output_payload, step.input_payload) for step in stored] == before
    refreshed = session.get(type(run), run.id)
    assert refreshed.approved_plan == plan_before
    assert refreshed.result_summary == summary_before
    assert session.scalar(select(func.count()).select_from(ResearchHypothesis)) == hypotheses
    assert session.scalar(select(func.count()).select_from(ResearchClaim)) == claims
    assert session.scalar(select(func.count()).select_from(ResearchEvidence)) == evidence


def test_incomplete_run_reports_missing_links(session: Session, client):
    question_id = session.scalar(
        select(ResearchQuestion.id).where(ResearchQuestion.slug == "operational-evidence-criteria")
    )
    run = create_run(
        session,
        RunDraft(
            question_id=question_id,
            title="Unfinished",
            objective="Leave the chain incomplete.",
            created_by_type="human",
            created_by_id="ada",
            occurred_at=WHEN,
        ),
    )
    session.commit()
    response = client.get(f"/api/v1/runs/{run.id}/provenance")
    assert response.status_code == 200
    report = response.json()
    assert report["positions"] == []
    assert report["arguments"] == []
    assert report["synthesis"] is None
    assert report["conclusion"] is None
    assert report["human_decision"] is None
    assert report["sources"]["status"] == "not_recorded"
    assert "No runtime steps are recorded." in report["gaps"]
    assert "No approved plan is recorded." in report["gaps"]
    assert "No human decision is recorded." in report["gaps"]
    assert client.get("/api/v1/runs/00000000-0000-4000-8000-000000000000/provenance").status_code == 404


def test_matching_conclusion_text_is_not_a_synthesis_link(session: Session, client):
    run = _completed_cycle(session)
    summary = dict(run.result_summary)
    summary["findings"] = [
        item for item in summary["findings"] if item.get("role_key") != "synthesizer"
    ]
    run.result_summary = summary
    flag_modified(run, "result_summary")
    session.commit()
    report = client.get(f"/api/v1/runs/{run.id}/provenance").json()
    assert report["conclusion"]["text"] == summary["summary"]
    assert report["conclusion"]["synthesis_status"] == "not_established"
    assert report["conclusion"]["synthesis_id"] is None
    assert report["conclusion"]["synthesis_reason"] == "No explicit synthesis reference recorded."


def test_source_references_are_normalized(session: Session, client):
    run = _completed_cycle(session)
    step = session.scalar(
        select(ResearchRunStep).where(ResearchRunStep.run_id == run.id, ResearchRunStep.role_key == "explorer")
    )
    output = dict(step.output_payload)
    output.pop("source_references")
    step.output_payload = output
    flag_modified(step, "output_payload")
    session.commit()
    missing = client.get(f"/api/v1/runs/{run.id}/provenance").json()
    assert missing["sources"]["status"] == "not_recorded"
    assert missing["sources"]["items"] == []

    output["source_references"] = [{"title": "Recorded note", "secret": "drop-me"}]
    step.output_payload = output
    flag_modified(step, "output_payload")
    session.commit()
    recorded = client.get(f"/api/v1/runs/{run.id}/provenance").json()
    assert recorded["sources"]["status"] == "recorded"
    assert recorded["sources"]["items"] == [
        {"id": None, "title": "Recorded note", "locator": None, "retrieved_at": None}
    ]
    assert "drop-me" not in str(recorded)
    assert "secret" not in str(recorded["sources"])

    output["source_references"] = [{"secret": "drop-me"}]
    step.output_payload = output
    flag_modified(step, "output_payload")
    session.commit()
    invalid = client.get(f"/api/v1/runs/{run.id}/provenance").json()
    assert invalid["sources"]["status"] == "invalid"
    assert invalid["sources"]["items"] == []
    assert invalid["conclusion"]["source_status"] == "no_external_sources"


def test_unknown_role_is_not_classified_as_an_argument(session: Session, client):
    run = _completed_cycle(session)
    step = session.scalar(
        select(ResearchRunStep).where(ResearchRunStep.run_id == run.id, ResearchRunStep.role_key == "explorer")
    )
    step.role_key = "observer"
    session.commit()
    report = client.get(f"/api/v1/runs/{run.id}/provenance").json()
    assert report["unclassified"]
    assert all(item["kind"] == "UNCLASSIFIED" for item in report["unclassified"])
    assert all(item["origin"]["step_id"] != str(step.id) for item in report["arguments"])


def test_incomplete_review_event_does_not_establish_the_reviewer(session: Session, client):
    run = _completed_cycle(session)
    session.execute(
        text(
            """
            INSERT INTO research_events (
                id, event_type, schema_version, occurred_at, actor_type, actor_id,
                subject_type, subject_id, payload
            ) VALUES (
                gen_random_uuid(), 'research.run.completed', 1, NOW(), 'system', 'research-runtime',
                'research_run', :run_id, '{"to_status": "completed"}'::jsonb
            )
            """
        ),
        {"run_id": run.id},
    )
    session.commit()
    report = client.get(f"/api/v1/runs/{run.id}/provenance").json()
    assert report["human_decision"]["decision"] == "inconclusive"
    assert report["human_decision"]["status"] == "not_established"
    assert report["human_decision"]["reviewer_id"] is None
    assert report["human_decision"]["identity_verified"] is False


def test_synthesis_link_requires_the_referenced_step(session: Session, client):
    run = _completed_cycle(session)
    synthesizer = session.scalar(
        select(ResearchRunStep).where(
            ResearchRunStep.run_id == run.id,
            ResearchRunStep.role_key == "synthesizer",
        )
    )
    extra = ResearchRunStep(
        run_id=run.id,
        sequence=5,
        phase="synthesis",
        role_key="synthesizer",
        agent_id=synthesizer.agent_id,
        role_id=synthesizer.role_id,
        role_version=synthesizer.role_version,
        model_profile_id=synthesizer.model_profile_id,
        model_profile_version=synthesizer.model_profile_version,
        provider_key=synthesizer.provider_key,
        model_key=synthesizer.model_key,
        status="succeeded",
        input_payload={"prior_steps": []},
        output_payload=dict(synthesizer.output_payload),
        output_schema_version=1,
        execution_metadata={"provider_type": "mock"},
    )
    session.add(extra)
    session.commit()
    mismatched = client.get(f"/api/v1/runs/{run.id}/provenance").json()
    assert mismatched["synthesis"]["origin"]["step_id"] == str(extra.id)
    assert mismatched["conclusion"]["synthesis_status"] == "not_established"
    assert mismatched["conclusion"]["synthesis_id"] is None

    summary = dict(run.result_summary)
    summary["findings"] = list(summary["findings"]) + [{"role_key": "synthesizer"}]
    run.result_summary = summary
    flag_modified(run, "result_summary")
    session.commit()
    ambiguous = client.get(f"/api/v1/runs/{run.id}/provenance").json()
    assert ambiguous["conclusion"]["synthesis_status"] == "not_established"
    assert ambiguous["conclusion"]["synthesis_reason"] == "No explicit synthesis reference recorded."


def test_prior_steps_cannot_point_forward_or_to_themselves(session: Session, client):
    run = _completed_cycle(session)
    explorer = session.scalar(
        select(ResearchRunStep).where(ResearchRunStep.run_id == run.id, ResearchRunStep.role_key == "explorer")
    )
    critic = session.scalar(
        select(ResearchRunStep).where(ResearchRunStep.run_id == run.id, ResearchRunStep.role_key == "critic")
    )
    synthesizer = session.scalar(
        select(ResearchRunStep).where(
            ResearchRunStep.run_id == run.id,
            ResearchRunStep.role_key == "synthesizer",
        )
    )
    explorer_input = dict(explorer.input_payload)
    explorer_input["prior_steps"] = [{"step_id": str(synthesizer.id)}]
    explorer.input_payload = explorer_input
    flag_modified(explorer, "input_payload")
    session.commit()
    future = client.get(f"/api/v1/runs/{run.id}/provenance").json()
    explorer_item = next(item for item in future["arguments"] if item["origin"]["step_id"] == str(explorer.id))
    assert explorer_item["based_on_status"] == "not_established"
    assert explorer_item["based_on_step_ids"] == []

    critic_input = dict(critic.input_payload)
    critic_input["prior_steps"] = [{"step_id": str(critic.id)}]
    critic.input_payload = critic_input
    flag_modified(critic, "input_payload")
    session.commit()
    own = client.get(f"/api/v1/runs/{run.id}/provenance").json()
    critic_item = next(item for item in own["critique"] if item["origin"]["step_id"] == str(critic.id))
    assert critic_item["based_on_status"] == "not_established"
    assert critic_item["based_on_step_ids"] == []


def test_proposed_plan_is_not_treated_as_the_executed_plan(session: Session, client):
    question_id = session.scalar(
        select(ResearchQuestion.id).where(ResearchQuestion.slug == "operational-evidence-criteria")
    )
    run = create_run(
        session,
        RunDraft(
            question_id=question_id,
            title="Proposed only",
            objective="Keep the proposal unapproved.",
            created_by_type="human",
            created_by_id="ada",
            occurred_at=WHEN,
        ),
    )
    transition_run(
        session,
        TransitionDraft(
            run_id=run.id,
            target=RunStatus.PLAN_PROPOSED,
            actor_type="human",
            actor_id="ada",
            occurred_at=WHEN,
            proposed_plan={
                "steps": [
                    {
                        "input": {
                            "positions": [
                                {
                                    "key": "a",
                                    "title": "Functional Evidence",
                                    "statement": "A proposed position.",
                                    "limit": "Not approved.",
                                }
                            ]
                        }
                    }
                ]
            },
        ),
    )
    session.commit()
    report = client.get(f"/api/v1/runs/{run.id}/provenance").json()
    assert report["positions"] == []
    assert report["scenario"] is None
    assert "No approved plan is recorded." in report["gaps"]


def test_provenance_schema_rejects_an_extra_field():
    from pydantic import ValidationError

    from app.api.schemas.provenance import ProvenanceResponse

    with pytest.raises(ValidationError):
        ProvenanceResponse.model_validate({"run_id": "x", "unexpected": True})
