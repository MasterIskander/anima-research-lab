import uuid
from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.application.agents import AgentDraft, AgentStatusChange, register_agent, change_agent_status
from app.application.model_profiles import ProfileDraft, ProfileStatusChange, create_model_profile, change_model_profile_status
from app.application.runs import RunDraft, create_run
from app.core.config import settings
from app.domain.agents import default_role_id
from app.infrastructure.models import Agent, ResearchEvent, ResearchQuestion, ResearchRunStep


WHEN = datetime(2026, 8, 2, 12, 0, tzinfo=UTC)
TOKEN = "test-operator-token"
HEADERS = {"X-Anima-Operator-Token": TOKEN}


@pytest.fixture(autouse=True)
def isolated_management(session: Session, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr(settings, "anima_operator_token", TOKEN)
    session.rollback()
    session.execute(text("DELETE FROM research_run_steps"))
    session.execute(text("DELETE FROM research_runs"))
    session.execute(text("DELETE FROM agent_model_profiles"))
    session.execute(text("DELETE FROM agent_role_assignments"))
    session.execute(text("DELETE FROM agents"))
    session.execute(text("TRUNCATE TABLE research_events"))
    session.commit()
    yield


def _role_id(role_key: str = "explorer") -> str:
    return str(default_role_id(role_key))


def _create(client, **overrides: object):
    payload = {
        "display_name": "Field Explorer",
        "description": "Looks for competing explanations.",
        "role_id": _role_id("explorer"),
    }
    payload.update(overrides)
    return client.post("/api/v1/agents", json=payload, headers=HEADERS)


def test_create_list_and_read_laboratory_agent(client, session: Session):
    created = _create(client)
    assert created.status_code == 201
    body = created.json()
    assert body["display_name"] == "Field Explorer"
    assert body["origin"] == "laboratory"
    assert body["status"] == "active"
    assert body["assignments"][0]["role"]["role_key"] == "explorer"
    listed = client.get("/api/v1/agents")
    assert listed.status_code == 200
    assert listed.json()["items"][0]["id"] == body["id"]
    fetched = client.get(f"/api/v1/agents/{body['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["slug"] == "field-explorer"
    stored = session.get(Agent, uuid.UUID(body["id"]))
    assert stored is not None
    assert stored.origin.value == "laboratory"


def test_update_name_description_and_role(client):
    created = _create(client).json()
    updated = client.patch(
        f"/api/v1/agents/{created['id']}",
        json={
            "display_name": "Field Analyst",
            "description": "Compares recorded arguments.",
            "role_id": _role_id("analyst"),
        },
        headers=HEADERS,
    )
    assert updated.status_code == 200
    body = updated.json()
    assert body["display_name"] == "Field Analyst"
    assert body["description"] == "Compares recorded arguments."
    active = [item for item in body["assignments"] if item["revoked_at"] is None]
    assert len(active) == 1
    assert active[0]["role"]["role_key"] == "analyst"
    revoked = [item for item in body["assignments"] if item["revoked_at"] is not None]
    assert revoked[0]["role"]["role_key"] == "explorer"


def test_deactivate_and_activate_laboratory_agent(client):
    created = _create(client).json()
    disabled = client.post(f"/api/v1/agents/{created['id']}/deactivate", headers=HEADERS)
    assert disabled.status_code == 200
    assert disabled.json()["status"] == "disabled"
    active = client.post(f"/api/v1/agents/{created['id']}/activate", headers=HEADERS)
    assert active.status_code == 200
    assert active.json()["status"] == "active"


def test_invalid_create_payload_is_rejected(client):
    missing_name = client.post(
        "/api/v1/agents",
        json={"role_id": _role_id()},
        headers=HEADERS,
    )
    extra = _create(client, id=str(uuid.uuid4()), status="archived")
    assert missing_name.status_code == 422
    assert extra.status_code == 422


def test_unknown_role_and_profile_are_rejected(client, session: Session):
    unknown_role = _create(client, role_id=str(uuid.uuid4()))
    assert unknown_role.status_code == 404
    created = _create(client).json()
    unknown_profile = client.patch(
        f"/api/v1/agents/{created['id']}",
        json={"model_profile_id": str(uuid.uuid4())},
        headers=HEADERS,
    )
    assert unknown_profile.status_code == 400
    other = _create(client, display_name="Other Agent").json()
    profile = create_model_profile(
        session,
        ProfileDraft(
            agent_id=uuid.UUID(other["id"]),
            profile_key="default",
            provider_key="mock",
            model_key="mock-sim-1",
            display_name="Other mock",
            occurred_at=WHEN,
            actor_type="human",
            actor_id="registry-clerk",
        ),
    )
    change_model_profile_status(
        session,
        ProfileStatusChange(
            profile_id=profile.id,
            status="active",
            occurred_at=WHEN,
            actor_type="human",
            actor_id="registry-clerk",
            make_default=True,
        ),
    )
    session.commit()
    foreign = client.patch(
        f"/api/v1/agents/{created['id']}",
        json={"model_profile_id": str(profile.id)},
        headers=HEADERS,
    )
    assert foreign.status_code == 400


def test_system_agent_cannot_be_changed_or_deleted(client, session: Session):
    agent = register_agent(
        session,
        AgentDraft(
            slug="sentience-explorer",
            display_name="SENTIENCE-EXPLORER",
            agent_type="internal",
            origin="system",
            occurred_at=WHEN,
            actor_type="human",
            actor_id="ada",
        ),
    )
    change_agent_status(
        session,
        AgentStatusChange(
            agent_id=agent.id,
            status="active",
            occurred_at=WHEN,
            actor_type="human",
            actor_id="ada",
        ),
    )
    session.commit()
    patched = client.patch(
        f"/api/v1/agents/{agent.id}",
        json={"display_name": "Changed"},
        headers=HEADERS,
    )
    disabled = client.post(f"/api/v1/agents/{agent.id}/deactivate", headers=HEADERS)
    deleted = client.delete(f"/api/v1/agents/{agent.id}", headers=HEADERS)
    assert patched.status_code == 409
    assert disabled.status_code == 409
    assert deleted.status_code == 405
    session.refresh(agent)
    assert agent.display_name == "SENTIENCE-EXPLORER"
    assert agent.status.value == "active"


def test_historical_step_keeps_agent_after_rename(client, session: Session):
    created = _create(client).json()
    question_id = session.scalar(
        select(ResearchQuestion.id).where(ResearchQuestion.slug == "operational-evidence-criteria")
    )
    assert question_id is not None
    run = create_run(
        session,
        RunDraft(
            question_id=question_id,
            title="History run",
            objective="Keep the stored agent id.",
            created_by_type="human",
            created_by_id="ada",
            occurred_at=WHEN,
        ),
    )
    session.commit()
    profile = create_model_profile(
        session,
        ProfileDraft(
            agent_id=uuid.UUID(created["id"]),
            profile_key="default",
            provider_key="mock",
            model_key="mock-sim-1",
            display_name="History mock",
            occurred_at=WHEN,
            actor_type="human",
            actor_id="ada",
        ),
    )
    change_model_profile_status(
        session,
        ProfileStatusChange(
            profile_id=profile.id,
            status="active",
            occurred_at=WHEN,
            actor_type="human",
            actor_id="ada",
            make_default=True,
        ),
    )
    session.commit()
    session.execute(
        text(
            """
            INSERT INTO research_run_steps (
                id, run_id, sequence, phase, role_key, agent_id, role_id, role_version,
                model_profile_id, model_profile_version, provider_key, model_key,
                status, input_payload, execution_metadata
            ) VALUES (
                :id, :run_id, 1, 'exploration', 'explorer', :agent_id, :role_id, 1,
                :profile_id, 1, 'mock', 'mock-sim-1',
                'succeeded', '{}'::jsonb, '{}'::jsonb
            )
            """
        ),
        {
            "id": uuid.uuid4(),
            "run_id": run.id,
            "agent_id": uuid.UUID(created["id"]),
            "role_id": default_role_id("explorer"),
            "profile_id": profile.id,
        },
    )
    session.commit()
    renamed = client.patch(
        f"/api/v1/agents/{created['id']}",
        json={"display_name": "Renamed Explorer"},
        headers=HEADERS,
    )
    assert renamed.status_code == 200
    step = session.scalar(select(ResearchRunStep).where(ResearchRunStep.agent_id == uuid.UUID(created["id"])))
    assert step is not None
    assert step.agent_id == uuid.UUID(created["id"])
    events = session.scalars(select(ResearchEvent).where(ResearchEvent.subject_id == uuid.UUID(created["id"]))).all()
    assert events


def test_mutations_require_operator_token(client, monkeypatch: pytest.MonkeyPatch):
    missing = client.post(
        "/api/v1/agents",
        json={"display_name": "No Token", "role_id": _role_id()},
    )
    wrong = client.post(
        "/api/v1/agents",
        json={"display_name": "Wrong Token", "role_id": _role_id()},
        headers={"X-Anima-Operator-Token": "nope"},
    )
    monkeypatch.setattr(settings, "anima_operator_token", "")
    unset = client.post(
        "/api/v1/agents",
        json={"display_name": "Unset", "role_id": _role_id()},
        headers=HEADERS,
    )
    assert missing.status_code == 401
    assert wrong.status_code == 401
    assert unset.status_code == 503
