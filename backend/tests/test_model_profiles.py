import asyncio
import os
import threading
import time
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.application.agents import AgentDraft, AgentStatusChange, register_agent, change_agent_status
from app.application.model_profiles import (
    ProfileDraft,
    ProfileInvocation,
    ProfileStatusChange,
    ProfileVersionDraft,
    _raise_profile_conflict,
    change_model_profile_status,
    create_model_profile,
    create_model_profile_version,
    invoke_model_profile,
)
from app.domain.agents import AgentStatus
from app.domain.model_profiles import ModelProfileError, ProfileStatus
from app.infrastructure.models import Agent, AgentModelProfile, ResearchClaim, ResearchEvent, ResearchRun
from app.providers.contract import STREAMING, ProviderRequest
from app.providers.errors import (
    InvalidProviderResponse,
    ProviderConfigurationError,
    ProviderTimeout,
    UnsupportedCapability,
)
from app.providers.mock import MOCK_PROVIDER_VERSION
from app.providers.registry import get_provider


BACKEND_ROOT = Path(__file__).resolve().parents[1]
WHEN = datetime(2026, 8, 3, 9, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def isolated_profiles(session: Session) -> Iterator[None]:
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


def _agent(session: Session, **overrides: object) -> Agent:
    values: dict[str, object] = {
        "slug": "analyst-one",
        "display_name": "Analyst One",
        "agent_type": "internal",
        "occurred_at": WHEN,
        "actor_type": "human",
        "actor_id": "registry-clerk",
        "description": "A laboratory participant.",
    }
    values.update(overrides)
    return register_agent(session, AgentDraft(**values))


def _activate_agent(session: Session, agent: Agent) -> None:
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


def _profile(session: Session, agent: Agent, **overrides: object) -> AgentModelProfile:
    values: dict[str, object] = {
        "agent_id": agent.id,
        "profile_key": "default",
        "provider_key": "mock",
        "model_key": "mock-sim-1",
        "display_name": "Analyst simulation",
        "occurred_at": WHEN,
        "actor_type": "human",
        "actor_id": "registry-clerk",
        "description": "Technical configuration. Not a research result.",
        "configuration": {"temperature": 0, "max_tokens": 32},
    }
    values.update(overrides)
    return create_model_profile(session, ProfileDraft(**values))


def _activate(session: Session, profile: AgentModelProfile, **overrides: object) -> AgentModelProfile:
    values: dict[str, object] = {
        "profile_id": profile.id,
        "status": ProfileStatus.ACTIVE,
        "occurred_at": WHEN,
        "actor_type": "human",
        "actor_id": "registry-clerk",
    }
    values.update(overrides)
    return change_model_profile_status(session, ProfileStatusChange(**values))


def test_profiles_start_empty_and_secrets_are_rejected(client, session: Session):
    assert client.get("/api/v1/model-profiles").json() == {"items": []}
    agent = _agent(session)
    _activate_agent(session, agent)
    session.commit()
    for configuration in (
        {"api_key": "should-not-be-stored"},
        {"auth_token": "should-not-be-stored"},
        {"password": "should-not-be-stored"},
        {"nested": {"client_secret": "should-not-be-stored"}},
    ):
        with pytest.raises(ModelProfileError, match="restricted"):
            _profile(session, agent, configuration=configuration)
    created = _profile(session, agent)
    session.commit()
    event = session.scalar(
        select(ResearchEvent).where(ResearchEvent.event_type == "agent.model_profile.created")
    )
    assert event is not None
    assert event.subject_type == "agent_model_profile"
    assert event.subject_id == created.id
    assert "should-not-be-stored" not in str(event.payload)
    assert "configuration" not in event.payload
    assert created.configuration["max_tokens"] == 32


def test_profile_versions_stay_immutable(session: Session):
    agent = _agent(session)
    _activate_agent(session, agent)
    original = _profile(session, agent, configuration={"temperature": 0})
    session.commit()
    with pytest.raises(DBAPIError, match="immutable"):
        session.execute(
            text("UPDATE agent_model_profiles SET model_key = 'other-model' WHERE id = :id"),
            {"id": original.id},
        )
    session.rollback()
    with pytest.raises(DBAPIError, match="restricted information"):
        session.execute(
            text(
                """
                INSERT INTO agent_model_profiles (
                    id, agent_id, profile_key, version, provider_key, model_key,
                    display_name, configuration, status
                ) VALUES (
                    :id, :agent_id, 'secret-profile', 1, 'mock', 'mock-sim-1',
                    'Secret', CAST(:configuration AS jsonb), 'draft'::agent_model_profile_status
                )
                """
            ),
            {
                "id": uuid.uuid4(),
                "agent_id": agent.id,
                "configuration": '{"api_key": "raw"}',
            },
        )
    session.rollback()
    later = create_model_profile_version(
        session,
        ProfileVersionDraft(
            agent_id=agent.id,
            profile_key="default",
            version=2,
            provider_key="mock",
            model_key="mock-sim-2",
            display_name="Analyst simulation",
            occurred_at=WHEN,
            actor_type="human",
            actor_id="registry-clerk",
            configuration={"temperature": 1},
        ),
    )
    session.commit()
    stored = session.get(AgentModelProfile, original.id)
    assert stored is not None
    assert stored.model_key == "mock-sim-1"
    assert stored.configuration == {"temperature": 0}
    assert later.version == 2
    assert later.model_key == "mock-sim-2"
    with pytest.raises(ModelProfileError, match="next version"):
        create_model_profile_version(
            session,
            ProfileVersionDraft(
                agent_id=agent.id,
                profile_key="default",
                version=4,
                provider_key="mock",
                model_key="mock-sim-4",
                display_name="Skipped",
                occurred_at=WHEN,
                actor_type="human",
                actor_id="registry-clerk",
            ),
        )


def test_one_active_version_and_one_default(session: Session):
    agent = _agent(session)
    _activate_agent(session, agent)
    first = _activate(session, _profile(session, agent))
    critique = _profile(session, agent, profile_key="critique", display_name="Critique simulation")
    second = _activate(session, critique, make_default=True)
    session.commit()
    assert session.get(AgentModelProfile, first.id).is_default is False
    assert second.is_default is True
    with pytest.raises(ModelProfileError, match="already has an active version"):
        _activate(
            session,
            create_model_profile_version(
                session,
                ProfileVersionDraft(
                    agent_id=agent.id,
                    profile_key="default",
                    version=2,
                    provider_key="mock",
                    model_key="mock-sim-2",
                    display_name="Analyst simulation",
                    occurred_at=WHEN,
                    actor_type="human",
                    actor_id="registry-clerk",
                ),
            ),
        )
    with pytest.raises(ModelProfileError, match="another active profile"):
        change_model_profile_status(
            session,
            ProfileStatusChange(
                profile_id=second.id,
                status=ProfileStatus.DEPRECATED,
                occurred_at=WHEN,
                actor_type="human",
                actor_id="registry-clerk",
            ),
        )
    with pytest.raises(IntegrityError):
        session.execute(
            text(
                """
                INSERT INTO agent_model_profiles (
                    id, agent_id, profile_key, version, provider_key, model_key,
                    display_name, configuration, status, is_default
                ) VALUES (
                    :id, :agent_id, 'default', 9, 'mock', 'mock-sim-9',
                    'Conflict', '{}'::jsonb, 'active'::agent_model_profile_status, false
                )
                """
            ),
            {"id": uuid.uuid4(), "agent_id": agent.id},
        )
    session.rollback()


def test_status_graph_and_profile_event_rollback(migrated_database: str, session: Session):
    agent = _agent(session)
    _activate_agent(session, agent)
    profile = _activate(session, _profile(session, agent))
    session.commit()
    retired = change_model_profile_status(
        session,
        ProfileStatusChange(
            profile_id=profile.id,
            status=ProfileStatus.ARCHIVED,
            occurred_at=WHEN,
            actor_type="human",
            actor_id="registry-clerk",
        ),
    )
    session.commit()
    assert retired.status == ProfileStatus.ARCHIVED
    assert retired.is_default is False
    with pytest.raises(ModelProfileError, match="cannot change"):
        change_model_profile_status(
            session,
            ProfileStatusChange(
                profile_id=profile.id,
                status=ProfileStatus.ACTIVE,
                occurred_at=WHEN,
                actor_type="human",
                actor_id="registry-clerk",
            ),
        )
    session.rollback()
    engine = create_engine(migrated_database, pool_pre_ping=True)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    worker = factory()
    try:
        created = _profile(worker, agent, profile_key="rollback")
        assert created.status == ProfileStatus.DRAFT
        worker.rollback()
    finally:
        worker.close()
    checker = factory()
    try:
        assert (
            checker.scalar(
                select(func.count())
                .select_from(AgentModelProfile)
                .where(AgentModelProfile.profile_key == "rollback")
            )
            == 0
        )
        assert (
            checker.scalar(
                select(func.count())
                .select_from(ResearchEvent)
                .where(ResearchEvent.event_type == "agent.model_profile.created")
                .where(ResearchEvent.payload["profile_key"].astext == "rollback")
            )
            == 0
        )
    finally:
        checker.close()
        engine.dispose()


def test_mock_provider_is_deterministic_and_does_not_research(session: Session):
    with pytest.raises(ProviderConfigurationError, match="not registered"):
        get_provider("openai")
    provider = get_provider("mock")
    request = ProviderRequest(
        request_id=uuid.UUID("11111111-1111-4111-8111-111111111111"),
        agent_id=uuid.UUID("22222222-2222-4222-8222-222222222222"),
        role_key="analyst",
        model_profile_id=uuid.UUID("33333333-3333-4333-8333-333333333333"),
        model_profile_version=1,
        provider_key="mock",
        model_key="mock-sim-1",
        system_instruction="private-instruction-should-not-be-stored",
        user_input="Summarise the question.",
        structured_output_schema={
            "type": "object",
            "properties": {"note": {"type": "string"}, "score": {"type": "integer"}},
            "required": ["note", "score"],
        },
    )
    first = asyncio.run(provider.complete(request))
    second = asyncio.run(provider.complete(
        ProviderRequest(
            request_id=uuid.uuid4(),
            agent_id=request.agent_id,
            role_key=request.role_key,
            model_profile_id=request.model_profile_id,
            model_profile_version=request.model_profile_version,
            provider_key=request.provider_key,
            model_key=request.model_key,
            system_instruction=request.system_instruction,
            user_input=request.user_input,
            structured_output_schema=request.structured_output_schema,
        )
    ))
    assert first.output == second.output
    assert first.structured_output == second.structured_output
    assert first.execution_metadata["provider_type"] == "mock"
    assert first.execution_metadata["deterministic"] is True
    assert first.execution_metadata["mock_provider_version"] == MOCK_PROVIDER_VERSION
    assert first.execution_metadata["execution_mode"] == "simulation"
    assert "private-instruction-should-not-be-stored" not in str(first.execution_metadata)
    assert first.structured_output is not None
    assert str(first.structured_output["note"]).startswith("mock:")
    with pytest.raises(UnsupportedCapability):
        asyncio.run(provider.complete(
            ProviderRequest(
                request_id=request.request_id,
                agent_id=request.agent_id,
                role_key=request.role_key,
                model_profile_id=request.model_profile_id,
                model_profile_version=1,
                provider_key="mock",
                model_key="mock-sim-1",
                system_instruction="instruction",
                user_input="input",
                requested_capabilities=frozenset({STREAMING}),
            )
        ))
    with pytest.raises(ProviderTimeout):
        asyncio.run(provider.complete(
            ProviderRequest(
                request_id=request.request_id,
                agent_id=request.agent_id,
                role_key=request.role_key,
                model_profile_id=request.model_profile_id,
                model_profile_version=1,
                provider_key="mock",
                model_key="mock-sim-1",
                system_instruction="instruction",
                user_input="input",
                metadata={"simulation_fault": "timeout"},
            )
        ))
    agent = _agent(session)
    _activate_agent(session, agent)
    profile = _activate(session, _profile(session, agent))
    session.commit()
    claims = session.scalar(select(func.count()).select_from(ResearchClaim))
    runs = session.scalar(select(func.count()).select_from(ResearchRun))
    events = session.scalar(select(func.count()).select_from(ResearchEvent))
    result = asyncio.run(invoke_model_profile(
        session,
        ProfileInvocation(
            profile_id=profile.id,
            role_key="analyst",
            system_instruction="private-instruction-should-not-be-stored",
            user_input="Summarise the question.",
            request_id=uuid.uuid4(),
        ),
    ))
    session.commit()
    assert result.model_key == "mock-sim-1"
    assert result.provider_key == "mock"
    assert session.scalar(select(func.count()).select_from(ResearchClaim)) == claims
    assert session.scalar(select(func.count()).select_from(ResearchRun)) == runs
    assert session.scalar(select(func.count()).select_from(ResearchEvent)) == events


def test_model_profile_api_is_read_only(client, session: Session):
    agent = _agent(session, slug="beta-agent", display_name="Beta")
    _activate_agent(session, agent)
    profile = _activate(session, _profile(session, agent))
    other = _agent(session, slug="gamma-agent", display_name="Gamma")
    _activate_agent(session, other)
    session.commit()
    listed = client.get("/api/v1/model-profiles", params={"provider_key": "mock", "limit": 1})
    nested = client.get(f"/api/v1/agents/{agent.id}/model-profiles")
    detail = client.get(f"/api/v1/model-profiles/{profile.id}")
    missing_agent = client.get(f"/api/v1/agents/{uuid.uuid4()}/model-profiles")
    missing_profile = client.get(f"/api/v1/model-profiles/{uuid.uuid4()}")
    bad_status = client.get("/api/v1/model-profiles", params={"status": "training"})
    assert listed.status_code == 200
    assert listed.json()["items"][0]["version"] == 1
    assert listed.json()["items"][0]["agent"]["slug"] == "beta-agent"
    assert nested.json()["items"][0]["id"] == str(profile.id)
    assert detail.json()["is_default"] is True
    assert detail.json()["configuration"] == {"temperature": 0, "max_tokens": 32}
    assert missing_agent.status_code == 404
    assert missing_profile.status_code == 404
    assert bad_status.status_code == 422
    assert client.post("/api/v1/model-profiles", json={}).status_code == 405
    assert client.patch(f"/api/v1/model-profiles/{profile.id}", json={}).status_code == 405
    assert client.get("/api/v1/agents").status_code == 200
    assert client.get("/api/v1/roles").status_code == 200


def test_model_profile_migration_downgrade_and_upgrade(migrated_database: str, session: Session):
    session.close()
    os.environ["ALEMBIC_DATABASE_URL"] = migrated_database
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    engine = create_engine(migrated_database)
    try:
        with engine.connect() as connection:
            roles = connection.scalar(text("SELECT count(*) FROM agent_roles"))
            assert connection.scalar(text("SELECT to_regclass('agent_model_profiles')")) is not None
        command.downgrade(config, "0008_agent_registry")
        with engine.connect() as connection:
            assert connection.scalar(text("SELECT to_regclass('agent_model_profiles')")) is None
            assert connection.scalar(text("SELECT count(*) FROM agent_roles")) == roles
            assert connection.scalar(text("SELECT to_regclass('agents')")) is not None
    finally:
        command.upgrade(config, "head")
        with engine.connect() as connection:
            assert connection.scalar(text("SELECT count(*) FROM agent_model_profiles")) == 0
            assert connection.scalar(text("SELECT count(*) FROM agents")) == 0
        engine.dispose()


def _request(schema: dict) -> ProviderRequest:
    return ProviderRequest(
        request_id=uuid.UUID("11111111-1111-4111-8111-111111111111"),
        agent_id=uuid.UUID("22222222-2222-4222-8222-222222222222"),
        role_key="analyst",
        model_profile_id=uuid.UUID("33333333-3333-4333-8333-333333333333"),
        model_profile_version=1,
        provider_key="mock",
        model_key="mock-sim-1",
        system_instruction="instruction",
        user_input="input",
        structured_output_schema=schema,
    )


def test_mock_schema_obeys_supported_constraints():
    provider = get_provider("mock")
    schema = {
        "type": "object",
        "additionalProperties": False,
        "required": ["count", "label", "code", "flags", "choice", "fixed"],
        "properties": {
            "count": {"type": "integer", "minimum": 10, "maximum": 20},
            "label": {"type": "string", "minLength": 20, "maxLength": 30},
            "code": {"type": "string", "pattern": "^mock-[0-9]{4}$"},
            "flags": {
                "type": "array",
                "minItems": 2,
                "maxItems": 3,
                "items": {
                    "type": "object",
                    "properties": {"on": {"type": "boolean"}},
                    "required": ["on"],
                },
            },
            "choice": {"type": "string", "enum": ["beta", "alpha"]},
            "fixed": {"const": "recorded"},
        },
    }
    first = asyncio.run(provider.complete(_request(schema)))
    second = asyncio.run(provider.complete(_request(schema)))
    assert first.structured_output == second.structured_output
    body = first.structured_output
    assert body is not None
    assert 10 <= body["count"] <= 20
    assert 20 <= len(body["label"]) <= 30
    assert body["code"] == "mock-0000"
    assert 2 <= len(body["flags"]) <= 3
    assert all(isinstance(item["on"], bool) for item in body["flags"])
    assert body["choice"] == "beta"
    assert body["fixed"] == "recorded"
    assert set(body) == {"count", "label", "code", "flags", "choice", "fixed"}
    with pytest.raises(InvalidProviderResponse, match="conflict"):
        asyncio.run(
            provider.complete(
                _request(
                    {
                        "type": "object",
                        "properties": {"n": {"type": "integer", "minimum": 10, "maximum": 5}},
                    }
                )
            )
        )
    with pytest.raises(UnsupportedCapability):
        asyncio.run(
            provider.complete(
                _request({"type": "object", "properties": {"n": {"type": "integer", "format": "int64"}}})
            )
        )
    with pytest.raises(UnsupportedCapability):
        asyncio.run(provider.complete(_request({"type": "object", "oneOf": [{"type": "object"}]})))


def test_concurrent_profile_activation_keeps_one_version(migrated_database: str, session: Session):
    agent = _agent(session, slug="concurrent-agent", display_name="Concurrent Agent")
    _activate_agent(session, agent)
    first = _profile(session, agent, profile_key="default")
    second = create_model_profile_version(
        session,
        ProfileVersionDraft(
            agent_id=agent.id,
            profile_key="default",
            version=2,
            provider_key="mock",
            model_key="mock-sim-2",
            display_name="Second version",
            occurred_at=WHEN,
            actor_type="human",
            actor_id="registry-clerk",
        ),
    )
    session.commit()
    engine = create_engine(migrated_database, pool_pre_ping=True)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    holder = factory()
    waiter = factory()
    holder_locked = threading.Event()
    waiter_started = threading.Event()
    errors: dict[str, object] = {}

    def activate(db: Session, profile_id: uuid.UUID) -> None:
        change_model_profile_status(
            db,
            ProfileStatusChange(
                profile_id=profile_id,
                status=ProfileStatus.ACTIVE,
                occurred_at=WHEN,
                actor_type="human",
                actor_id="registry-clerk",
            ),
        )

    def run_holder() -> None:
        try:
            activate(holder, first.id)
            holder_locked.set()
            assert waiter_started.wait(5)
            time.sleep(0.3)
            holder.commit()
        except Exception as exc:
            errors["holder"] = exc
            holder.rollback()
            holder_locked.set()

    def run_waiter() -> None:
        try:
            assert holder_locked.wait(5)
            waiter_started.set()
            waiter.execute(text("SET lock_timeout = '3s'"))
            activate(waiter, second.id)
            errors["waiter"] = "committed"
            waiter.commit()
        except ModelProfileError as exc:
            errors["waiter"] = exc
            waiter.rollback()
        except Exception as exc:
            errors["waiter"] = exc
            waiter.rollback()

    threads = (
        threading.Thread(target=run_holder),
        threading.Thread(target=run_waiter),
    )
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(8)
    holder.close()
    waiter.close()
    engine.dispose()
    assert "holder" not in errors
    assert isinstance(errors["waiter"], ModelProfileError)
    checker_engine = create_engine(migrated_database, pool_pre_ping=True)
    checker = sessionmaker(bind=checker_engine, expire_on_commit=False)()
    try:
        active = checker.scalars(
            select(AgentModelProfile).where(
                AgentModelProfile.agent_id == agent.id,
                AgentModelProfile.profile_key == "default",
                AgentModelProfile.status == ProfileStatus.ACTIVE,
            )
        ).all()
        assert [item.id for item in active] == [first.id]
        assert active[0].is_default is True
        assert (
            checker.scalar(
                select(func.count())
                .select_from(AgentModelProfile)
                .where(
                    AgentModelProfile.agent_id == agent.id,
                    AgentModelProfile.is_default.is_(True),
                    AgentModelProfile.status == ProfileStatus.ACTIVE,
                )
            )
            == 1
        )
        assert (
            checker.scalar(
                select(func.count())
                .select_from(ResearchEvent)
                .where(ResearchEvent.event_type == "agent.model_profile.status_changed")
            )
            == 1
        )
    finally:
        checker.close()
        checker_engine.dispose()


def test_unique_activation_conflict_is_a_domain_error(session: Session):
    agent = _agent(session, slug="conflict-agent", display_name="Conflict Agent")
    _activate_agent(session, agent)
    first = _activate(session, _profile(session, agent))
    second = create_model_profile_version(
        session,
        ProfileVersionDraft(
            agent_id=agent.id,
            profile_key="default",
            version=2,
            provider_key="mock",
            model_key="mock-sim-2",
            display_name="Second version",
            occurred_at=WHEN,
            actor_type="human",
            actor_id="registry-clerk",
        ),
    )
    session.commit()
    events_before = session.scalar(
        select(func.count())
        .select_from(ResearchEvent)
        .where(ResearchEvent.event_type == "agent.model_profile.status_changed")
    )
    try:
        session.execute(
            text(
                """
                UPDATE agent_model_profiles
                SET status = 'active'::agent_model_profile_status, is_default = false
                WHERE id = :id
                """
            ),
            {"id": second.id},
        )
        session.flush()
        raise AssertionError("The active profile index did not reject the second version")
    except IntegrityError as exc:
        with pytest.raises(ModelProfileError, match="conflicts"):
            _raise_profile_conflict(exc)
    session.rollback()
    stored = session.get(AgentModelProfile, second.id)
    assert stored is not None
    assert stored.status == ProfileStatus.DRAFT
    assert session.get(AgentModelProfile, first.id).status == ProfileStatus.ACTIVE
    assert (
        session.scalar(
            select(func.count())
            .select_from(ResearchEvent)
            .where(ResearchEvent.event_type == "agent.model_profile.status_changed")
        )
        == events_before
    )
