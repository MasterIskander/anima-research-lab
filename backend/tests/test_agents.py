import os
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session, sessionmaker

from app.application.agents import (
    AgentDraft,
    AgentStatusChange,
    AgentUpdate,
    AssignmentDraft,
    RevocationDraft,
    RoleDeprecation,
    RoleVersionDraft,
    ensure_default_roles,
    register_agent,
    assign_role,
    change_agent_status,
    create_role_version,
    deprecate_role_version,
    revoke_assignment,
    update_agent,
)
from app.core.config import settings
from app.domain.agents import AgentRegistryError, AgentStatus, RoleStatus, default_role_id
from app.domain.events import ActorType
from app.infrastructure.models import Agent, AgentRole, AgentRoleAssignment, ResearchEvent


BACKEND_ROOT = Path(__file__).resolve().parents[1]
WHEN = datetime(2026, 8, 2, 12, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def isolated_agents(session: Session) -> Iterator[None]:
    session.rollback()
    session.execute(text("DELETE FROM research_run_steps"))
    session.execute(text("DELETE FROM agent_model_profiles"))
    session.execute(text("DELETE FROM agent_role_assignments"))
    session.execute(text("DELETE FROM agents"))
    session.execute(text("DELETE FROM agent_roles WHERE version <> 1"))
    session.execute(text("UPDATE agent_roles SET status = 'active' WHERE version = 1"))
    session.execute(text("TRUNCATE TABLE research_events"))
    session.commit()
    yield


def _register(session: Session, **overrides: object) -> Agent:
    values: dict[str, object] = {
        "slug": "ada-observer",
        "display_name": "Ada Observer",
        "agent_type": "internal",
        "occurred_at": WHEN,
        "actor_type": "human",
        "actor_id": "registry-clerk",
        "description": "A laboratory participant. Not a model.",
    }
    values.update(overrides)
    return register_agent(session, AgentDraft(**values))


def _event_count(session: Session, event_type: str | None = None) -> int:
    statement = select(func.count()).select_from(ResearchEvent)
    if event_type is not None:
        statement = statement.where(ResearchEvent.event_type == event_type)
    return int(session.scalar(statement) or 0)


def test_agent_registry_starts_without_agents_or_events(client, session: Session):
    assert client.get("/api/v1/agents").json() == {"items": []}
    assert session.scalar(select(func.count()).select_from(Agent)) == 0
    assert _event_count(session) == 0


def test_default_roles_are_seeded_once_and_not_overwritten(session: Session):
    roles = session.scalars(select(AgentRole).order_by(AgentRole.role_key)).all()
    assert [role.role_key for role in roles] == [
        "analyst",
        "coordinator",
        "critic",
        "explorer",
        "synthesizer",
    ]
    assert all(role.version == 1 and role.status == RoleStatus.ACTIVE for role in roles)
    coordinator = session.get(AgentRole, default_role_id("coordinator"))
    assert coordinator is not None
    title = coordinator.title
    ensure_default_roles(session)
    session.commit()
    again = session.get(AgentRole, default_role_id("coordinator"))
    assert again is not None
    assert again.title == title
    assert session.scalar(select(func.count()).select_from(AgentRole)) == 5
    assert _event_count(session, "agent.role.created") == 0


def test_register_filter_and_reject_invalid_agents(client, session: Session):
    agent = _register(session)
    session.commit()
    other = _register(session, slug="external-scribe", display_name="External Scribe", agent_type="external")
    session.commit()

    listed = client.get("/api/v1/agents", params={"agent_type": "internal"})
    detail = client.get(f"/api/v1/agents/{agent.id}")
    missing = client.get(f"/api/v1/agents/{uuid.uuid4()}")
    invalid = client.get("/api/v1/agents", params={"agent_type": "robot"})

    assert [item["slug"] for item in listed.json()["items"]] == ["ada-observer"]
    assert detail.json()["display_name"] == "Ada Observer"
    assert detail.json()["status"] == "draft"
    assert missing.status_code == 404
    assert invalid.status_code == 422
    assert other.agent_type.value == "external"

    with pytest.raises(AgentRegistryError, match="slug"):
        _register(session, slug="ada-observer", display_name="Another Ada")
    with pytest.raises(AgentRegistryError, match="agent_type"):
        _register(session, slug="bad-type", agent_type="model")
    with pytest.raises(AgentRegistryError, match="display_name"):
        _register(session, slug="nameless", display_name="  ")


def test_agent_status_changes_keep_history(session: Session):
    agent = _register(session)
    session.commit()
    for target in (AgentStatus.ACTIVE, AgentStatus.DISABLED, AgentStatus.ACTIVE, AgentStatus.ARCHIVED):
        change_agent_status(
            session,
            AgentStatusChange(
                agent_id=agent.id,
                status=target,
                occurred_at=WHEN,
                actor_type="human",
                actor_id="registry-clerk",
            ),
        )
        session.commit()
    stored = session.get(Agent, agent.id)
    assert stored is not None
    assert stored.status == AgentStatus.ARCHIVED
    with pytest.raises(AgentRegistryError, match="cannot change"):
        change_agent_status(
            session,
            AgentStatusChange(
                agent_id=agent.id,
                status=AgentStatus.ACTIVE,
                occurred_at=WHEN,
                actor_type="human",
                actor_id="registry-clerk",
            ),
        )
    assert session.get(Agent, agent.id).display_name == "Ada Observer"
    assert _event_count(session, "agent.agent.status_changed") == 4


def test_role_version_is_immutable_and_a_new_version_can_be_created(session: Session):
    role = session.get(AgentRole, default_role_id("analyst"))
    assert role is not None
    with pytest.raises(DBAPIError, match="immutable"):
        session.execute(
            text("UPDATE agent_roles SET title = 'Changed' WHERE id = :id"),
            {"id": role.id},
        )
    session.rollback()
    with pytest.raises(AgentRegistryError, match="positive integer"):
        create_role_version(
            session,
            RoleVersionDraft(
                role_key="analyst",
                version=0,
                title="Analyst",
                description="A later definition.",
                responsibilities=["Examine evidence."],
                constraints=["Does not score truth."],
                occurred_at=WHEN,
                actor_type="human",
                actor_id="registry-clerk",
            ),
        )
    created = create_role_version(
        session,
        RoleVersionDraft(
            role_key="analyst",
            version=2,
            title="Analyst",
            description="A later definition that still does not score truth.",
            responsibilities=["Examine evidence."],
            constraints=["Does not score truth."],
            occurred_at=WHEN,
            actor_type="human",
            actor_id="registry-clerk",
        ),
    )
    session.commit()
    original = session.get(AgentRole, role.id)
    assert original is not None
    assert original.title == "Analyst"
    assert original.version == 1
    assert created.version == 2
    assert _event_count(session, "agent.role.created") == 1


def test_assignments_revoke_and_reassign(session: Session):
    analyst = session.get(AgentRole, default_role_id("analyst"))
    critic = session.get(AgentRole, default_role_id("critic"))
    assert analyst is not None and critic is not None
    first = _register(session, slug="first-analyst")
    change_agent_status(
        session,
        AgentStatusChange(
            agent_id=first.id,
            status=AgentStatus.ACTIVE,
            occurred_at=WHEN,
            actor_type="human",
            actor_id="registry-clerk",
        ),
    )
    second = _register(session, slug="second-analyst", display_name="Second Analyst")
    change_agent_status(
        session,
        AgentStatusChange(
            agent_id=second.id,
            status=AgentStatus.ACTIVE,
            occurred_at=WHEN,
            actor_type="human",
            actor_id="registry-clerk",
        ),
    )
    session.commit()
    one = assign_role(
        session,
        AssignmentDraft(
            agent_id=first.id,
            role_id=analyst.id,
            occurred_at=WHEN,
            actor_type="human",
            actor_id="registry-clerk",
        ),
    )
    assign_role(
        session,
        AssignmentDraft(
            agent_id=first.id,
            role_id=critic.id,
            occurred_at=WHEN,
            actor_type="human",
            actor_id="registry-clerk",
        ),
    )
    assign_role(
        session,
        AssignmentDraft(
            agent_id=second.id,
            role_id=analyst.id,
            occurred_at=WHEN,
            actor_type="agent",
            actor_id=str(first.id),
        ),
    )
    session.commit()
    with pytest.raises(AgentRegistryError, match="already assigned"):
        assign_role(
            session,
            AssignmentDraft(
                agent_id=first.id,
                role_id=analyst.id,
                occurred_at=WHEN,
                actor_type="human",
                actor_id="registry-clerk",
            ),
        )
    revoke_assignment(
        session,
        RevocationDraft(
            assignment_id=one.id,
            occurred_at=datetime(2026, 8, 2, 13, 0, tzinfo=UTC),
            actor_type="human",
            actor_id="registry-clerk",
        ),
    )
    session.commit()
    with pytest.raises(AgentRegistryError, match="already revoked"):
        revoke_assignment(
            session,
            RevocationDraft(
                assignment_id=one.id,
                occurred_at=datetime(2026, 8, 2, 14, 0, tzinfo=UTC),
                actor_type="human",
                actor_id="registry-clerk",
            ),
        )
    reassigned = assign_role(
        session,
        AssignmentDraft(
            agent_id=first.id,
            role_id=analyst.id,
            occurred_at=datetime(2026, 8, 2, 15, 0, tzinfo=UTC),
            actor_type="human",
            actor_id="registry-clerk",
        ),
    )
    session.commit()
    assert reassigned.id != one.id
    assert session.get(AgentRoleAssignment, one.id).revoked_at is not None
    actor_event = session.scalar(
        select(ResearchEvent).where(
            ResearchEvent.event_type == "agent.role.assignment_created",
            ResearchEvent.actor_type == ActorType.AGENT,
        )
    )
    assert actor_event is not None
    assert actor_event.actor_id == str(first.id)
    assert isinstance(actor_event.actor_id, str)
    assert actor_event.subject_type == "agent_role_assignment"


def test_deprecated_roles_and_inactive_agents_reject_new_assignments(session: Session):
    role = session.get(AgentRole, default_role_id("explorer"))
    assert role is not None
    agent = _register(session, slug="explorer-one")
    change_agent_status(
        session,
        AgentStatusChange(
            agent_id=agent.id,
            status=AgentStatus.ACTIVE,
            occurred_at=WHEN,
            actor_type="human",
            actor_id="registry-clerk",
        ),
    )
    assignment = assign_role(
        session,
        AssignmentDraft(
            agent_id=agent.id,
            role_id=role.id,
            occurred_at=WHEN,
            actor_type="human",
            actor_id="registry-clerk",
        ),
    )
    session.commit()
    deprecate_role_version(
        session,
        RoleDeprecation(
            role_id=role.id,
            occurred_at=WHEN,
            actor_type="human",
            actor_id="registry-clerk",
        ),
    )
    session.commit()
    assert session.get(AgentRole, role.id).status == RoleStatus.DEPRECATED
    assert session.get(AgentRoleAssignment, assignment.id) is not None
    other = _register(session, slug="explorer-two", display_name="Explorer Two")
    change_agent_status(
        session,
        AgentStatusChange(
            agent_id=other.id,
            status=AgentStatus.ACTIVE,
            occurred_at=WHEN,
            actor_type="human",
            actor_id="registry-clerk",
        ),
    )
    session.commit()
    with pytest.raises(AgentRegistryError, match="deprecated"):
        assign_role(
            session,
            AssignmentDraft(
                agent_id=other.id,
                role_id=role.id,
                occurred_at=WHEN,
                actor_type="human",
                actor_id="registry-clerk",
            ),
        )
    change_agent_status(
        session,
        AgentStatusChange(
            agent_id=other.id,
            status=AgentStatus.DISABLED,
            occurred_at=WHEN,
            actor_type="human",
            actor_id="registry-clerk",
        ),
    )
    session.commit()
    critic = session.get(AgentRole, default_role_id("critic"))
    with pytest.raises(AgentRegistryError, match="disabled or archived"):
        assign_role(
            session,
            AssignmentDraft(
                agent_id=other.id,
                role_id=critic.id,
                occurred_at=WHEN,
                actor_type="human",
                actor_id="registry-clerk",
            ),
        )


def test_registry_mutation_and_event_roll_back_together(migrated_database: str, session: Session):
    engine = create_engine(migrated_database, pool_pre_ping=True)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    worker = factory()
    try:
        agent = _register(worker, slug="rolled-back")
        assert agent.status == AgentStatus.DRAFT
        stored_event = worker.scalar(
            select(ResearchEvent).where(ResearchEvent.event_type == "agent.agent.registered")
        )
        assert stored_event is not None
        worker.rollback()
    finally:
        worker.close()
    checker = factory()
    try:
        assert checker.scalar(select(func.count()).select_from(Agent).where(Agent.slug == "rolled-back")) == 0
        assert (
            checker.scalar(
                select(func.count())
                .select_from(ResearchEvent)
                .where(ResearchEvent.event_type == "agent.agent.registered")
            )
            == 0
        )
    finally:
        checker.close()
        engine.dispose()
    assert session.scalar(select(func.count()).select_from(Agent)) == 0


def test_role_definition_text_is_not_an_executable_permission(session: Session):
    role = session.get(AgentRole, default_role_id("coordinator"))
    assert role is not None
    assert all(isinstance(item, str) for item in role.responsibilities)
    assert all(isinstance(item, str) for item in role.constraints)
    joined = " ".join(role.responsibilities + role.constraints).lower()
    assert "grant permission" not in joined or "does not grant permission" in joined


def test_append_only_events_and_string_actor_ids_remain(session: Session):
    agent = _register(session)
    session.commit()
    event = session.scalar(
        select(ResearchEvent).where(ResearchEvent.subject_id == agent.id)
    )
    assert event is not None
    assert event.subject_type == "agent"
    assert event.actor_id == "registry-clerk"
    assert isinstance(event.actor_id, str)
    with pytest.raises(DBAPIError, match="append-only"):
        session.execute(
            text("UPDATE research_events SET actor_id = 'changed' WHERE id = :id"),
            {"id": event.id},
        )
    session.rollback()
    assert session.get(ResearchEvent, event.id).actor_id == "registry-clerk"


def test_read_api_pagination_and_no_public_writes(
    client, session: Session, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(settings, "anima_operator_token", "test-operator-token")
    alpha = _register(session, slug="alpha-agent", display_name="Alpha")
    beta = _register(session, slug="beta-agent", display_name="Beta")
    session.commit()
    page = client.get("/api/v1/agents", params={"limit": 1, "offset": 0})
    second = client.get("/api/v1/agents", params={"limit": 1, "offset": 1})
    roles = client.get("/api/v1/roles")
    role = client.get("/api/v1/roles", params={"role_key": "critic", "version": 1})
    missing_role = client.get(f"/api/v1/roles/{uuid.uuid4()}")
    bad_version = client.get("/api/v1/roles", params={"version": 0})
    agent_roles = client.get(f"/api/v1/agents/{alpha.id}/roles")
    role_id = role.json()["items"][0]["id"]
    role_agents = client.get(f"/api/v1/roles/{role_id}/agents")
    missing_agent_roles = client.get(f"/api/v1/agents/{uuid.uuid4()}/roles")

    assert [item["display_name"] for item in page.json()["items"]] == ["Alpha"]
    assert [item["display_name"] for item in second.json()["items"]] == ["Beta"]
    assert {item["role_key"] for item in roles.json()["items"]} >= {
        "coordinator",
        "explorer",
        "analyst",
        "critic",
        "synthesizer",
    }
    assert role.json()["items"][0]["version"] == 1
    assert missing_role.status_code == 404
    assert bad_version.status_code == 422
    assert agent_roles.status_code == 200
    assert agent_roles.json()["id"] == str(alpha.id)
    assert role_agents.status_code == 200
    assert role_agents.json()["role_key"] == "critic"
    assert missing_agent_roles.status_code == 404
    assert client.post("/api/v1/agents", json={}).status_code == 401
    assert client.patch(f"/api/v1/agents/{alpha.id}", json={}).status_code == 401
    assert client.delete(f"/api/v1/roles/{beta.id}").status_code == 405
    assert client.get("/api/v1/programmes").status_code == 200
    assert client.get("/api/v1/events/count").status_code == 200
    assert client.get("/health").json()["status"] == "ok"


def test_agent_registry_migration_downgrade_and_upgrade(migrated_database: str, session: Session):
    session.close()
    os.environ["ALEMBIC_DATABASE_URL"] = migrated_database
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    engine = create_engine(migrated_database)
    try:
        with engine.connect() as connection:
            programmes = connection.scalar(text("SELECT count(*) FROM research_programmes"))
            assert connection.scalar(text("SELECT count(*) FROM agent_roles")) == 5
        command.downgrade(config, "0007_research_runs")
        with engine.connect() as connection:
            assert connection.scalar(text("SELECT to_regclass('agents')")) is None
            assert connection.scalar(text("SELECT count(*) FROM research_programmes")) == programmes
            assert connection.scalar(text("SELECT to_regclass('research_events')")) is not None
    finally:
        command.upgrade(config, "head")
        with engine.connect() as connection:
            assert connection.scalar(text("SELECT count(*) FROM agent_roles")) == 5
            assert connection.scalar(text("SELECT count(*) FROM agents")) == 0
        engine.dispose()
