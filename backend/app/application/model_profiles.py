import re
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.application.events import record_event
from app.domain.agents import AgentStatus
from app.domain.events import ActorType, EventDraft, EventRecordError, validate_event_input
from app.domain.model_profiles import (
    ModelProfileError,
    ProfileStatus,
    assert_profile_status,
    public_configuration,
)
from app.infrastructure.models import Agent, AgentModelProfile, ResearchEvent
from app.providers.contract import ProviderRequest, ProviderResponse
from app.providers.errors import ProviderConfigurationError
from app.providers.registry import get_provider

_SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_MODEL_KEY_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:+-]{0,119}$")


@dataclass(frozen=True, slots=True)
class ProfileDraft:
    agent_id: object
    profile_key: object
    provider_key: object
    model_key: object
    display_name: object
    occurred_at: object
    actor_type: object
    description: object = None
    configuration: object = None
    actor_id: object = None
    causation_id: object = None


@dataclass(frozen=True, slots=True)
class ProfileVersionDraft:
    agent_id: object
    profile_key: object
    version: object
    provider_key: object
    model_key: object
    display_name: object
    occurred_at: object
    actor_type: object
    description: object = None
    configuration: object = None
    actor_id: object = None
    causation_id: object = None


@dataclass(frozen=True, slots=True)
class ProfileStatusChange:
    profile_id: object
    status: object
    occurred_at: object
    actor_type: object
    actor_id: object = None
    causation_id: object = None
    make_default: bool = False


@dataclass(frozen=True, slots=True)
class ProfileInvocation:
    profile_id: object
    role_key: object
    system_instruction: object
    user_input: object
    request_id: object
    structured_output_schema: object = None
    metadata: object = None
    requested_capabilities: object = None


def create_model_profile(session: Session, draft: ProfileDraft) -> AgentModelProfile:
    agent = _lock_agent(session, _uuid(draft.agent_id, "agent_id"))
    _require_configurable_agent(agent)
    profile_key = _profile_key(draft.profile_key)
    if (
        session.scalar(
            select(AgentModelProfile.id).where(
                AgentModelProfile.agent_id == agent.id,
                AgentModelProfile.profile_key == profile_key,
            )
        )
        is not None
    ):
        raise ModelProfileError("This profile key already exists for the agent")
    return _insert_profile(
        session,
        agent=agent,
        profile_key=profile_key,
        version=1,
        provider_key=_provider_key(draft.provider_key),
        model_key=_model_key(draft.model_key),
        display_name=_required_text(draft.display_name, "display_name", 200),
        description=_optional_text(draft.description, "description", 8000),
        configuration=_configuration(draft.configuration),
        occurred_at=draft.occurred_at,
        actor_type=draft.actor_type,
        actor_id=draft.actor_id,
        causation_id=draft.causation_id,
        event_type="agent.model_profile.created",
        extra_payload={},
    )


def create_model_profile_version(session: Session, draft: ProfileVersionDraft) -> AgentModelProfile:
    agent = _lock_agent(session, _uuid(draft.agent_id, "agent_id"))
    _require_configurable_agent(agent)
    profile_key = _profile_key(draft.profile_key)
    version = _version(draft.version)
    current = session.scalar(
        select(AgentModelProfile.version)
        .where(
            AgentModelProfile.agent_id == agent.id,
            AgentModelProfile.profile_key == profile_key,
        )
        .order_by(AgentModelProfile.version.desc())
        .limit(1)
    )
    if current is None:
        raise ModelProfileError("The profile key does not exist for the agent")
    if version != current + 1:
        raise ModelProfileError("A new profile version must be the next version")
    return _insert_profile(
        session,
        agent=agent,
        profile_key=profile_key,
        version=version,
        provider_key=_provider_key(draft.provider_key),
        model_key=_model_key(draft.model_key),
        display_name=_required_text(draft.display_name, "display_name", 200),
        description=_optional_text(draft.description, "description", 8000),
        configuration=_configuration(draft.configuration),
        occurred_at=draft.occurred_at,
        actor_type=draft.actor_type,
        actor_id=draft.actor_id,
        causation_id=draft.causation_id,
        event_type="agent.model_profile.version_created",
        extra_payload={"previous_version": current},
    )


def change_model_profile_status(session: Session, draft: ProfileStatusChange) -> AgentModelProfile:
    profile_id = _uuid(draft.profile_id, "profile_id")
    agent_id = session.scalar(
        select(AgentModelProfile.agent_id).where(AgentModelProfile.id == profile_id)
    )
    if agent_id is None:
        raise ModelProfileError("Model profile not found")
    agent = _lock_agent(session, agent_id)
    profile = _lock_profile(session, profile_id)
    target = _profile_status(draft.status)
    assert_profile_status(profile.status, target)
    if draft.make_default and target != ProfileStatus.ACTIVE:
        raise ModelProfileError("Only an active model profile can be the default")
    actor_type, actor_id, occurred_at = _actor(
        session, draft.actor_type, draft.actor_id, draft.occurred_at
    )
    if target == ProfileStatus.ACTIVE:
        if agent.status in {AgentStatus.DISABLED, AgentStatus.ARCHIVED}:
            raise ModelProfileError("A disabled or archived agent cannot activate a model profile")
        conflict = session.scalar(
            select(AgentModelProfile.id).where(
                AgentModelProfile.agent_id == agent.id,
                AgentModelProfile.profile_key == profile.profile_key,
                AgentModelProfile.status == ProfileStatus.ACTIVE,
                AgentModelProfile.id != profile.id,
            )
        )
        if conflict is not None:
            raise ModelProfileError("This profile key already has an active version")
        become_default = draft.make_default or _active_default_id(session, agent.id) is None
        if become_default:
            _retire_previous_default(
                session,
                agent_id=agent.id,
                except_id=profile.id,
                occurred_at=occurred_at,
                actor_type=actor_type,
                actor_id=actor_id,
                causation_id=draft.causation_id,
                replaced_by=profile.id,
            )
        is_default = become_default
    else:
        if profile.is_default and _other_active_id(session, agent.id, profile.id) is not None:
            raise ModelProfileError(
                "Choose another active profile as the default before retiring this one"
            )
        is_default = False
    event = _event(
        event_type="agent.model_profile.status_changed",
        occurred_at=occurred_at,
        actor_type=actor_type,
        actor_id=actor_id,
        subject_id=profile.id,
        causation_id=draft.causation_id,
        payload={
            "profile_key": profile.profile_key,
            "version": profile.version,
            "from_status": profile.status.value,
            "to_status": target.value,
            "is_default": is_default,
        },
    )
    _validate_event(session, event)
    profile.status = target
    profile.is_default = is_default
    try:
        record_event(session, event)
    except IntegrityError as exc:
        _raise_profile_conflict(exc)
    return profile


async def invoke_model_profile(session: Session, draft: ProfileInvocation) -> ProviderResponse:
    """Call the profile's provider. This writes no research records and no ledger event."""

    profile = session.scalar(
        select(AgentModelProfile)
        .options(joinedload(AgentModelProfile.agent))
        .where(AgentModelProfile.id == _uuid(draft.profile_id, "profile_id"))
    )
    if profile is None:
        raise ModelProfileError("Model profile not found")
    if profile.status != ProfileStatus.ACTIVE:
        raise ModelProfileError("Only an active model profile can be invoked")
    if profile.agent.status in {AgentStatus.DISABLED, AgentStatus.ARCHIVED}:
        raise ModelProfileError("A disabled or archived agent cannot invoke a model profile")
    provider = get_provider(profile.provider_key)
    capabilities = draft.requested_capabilities
    if capabilities is None:
        requested: frozenset[str] = frozenset()
    elif isinstance(capabilities, frozenset) and all(isinstance(item, str) for item in capabilities):
        requested = capabilities
    else:
        raise ModelProfileError("requested capabilities are not valid")
    schema = draft.structured_output_schema
    if schema is not None and not isinstance(schema, dict):
        raise ModelProfileError("structured output schema must be a JSON object")
    metadata = draft.metadata
    if metadata is not None and not isinstance(metadata, dict):
        raise ModelProfileError("metadata must be a JSON object")
    if not isinstance(draft.request_id, uuid.UUID):
        raise ModelProfileError("request_id must be a UUID")
    request = ProviderRequest(
        request_id=draft.request_id,
        agent_id=profile.agent_id,
        role_key=_role_key(draft.role_key),
        model_profile_id=profile.id,
        model_profile_version=profile.version,
        provider_key=profile.provider_key,
        model_key=profile.model_key,
        system_instruction=_required_text(draft.system_instruction, "system_instruction", 8000),
        user_input=_required_text(draft.user_input, "user_input", 8000),
        structured_output_schema=schema,
        metadata=metadata,
        requested_capabilities=requested,
    )
    return await provider.complete(request)


def assign_default_profile(
    session: Session,
    *,
    agent_id: object,
    profile_id: object,
    occurred_at: object,
    actor_type: object,
    actor_id: object = None,
    causation_id: object = None,
) -> AgentModelProfile | None:
    """Make one active profile the default, or clear the default when profile_id is None."""

    agent = _lock_agent(session, _uuid(agent_id, "agent_id"))
    _require_configurable_agent(agent)
    actor_type_value, actor_id_value, occurred = _actor(session, actor_type, actor_id, occurred_at)
    if profile_id is None:
        current_id = _active_default_id(session, agent.id)
        if current_id is None:
            return None
        current = _lock_profile(session, current_id)
        event = _event(
            event_type="agent.model_profile.status_changed",
            occurred_at=occurred,
            actor_type=actor_type_value,
            actor_id=actor_id_value,
            subject_id=current.id,
            causation_id=causation_id,
            payload={
                "profile_key": current.profile_key,
                "version": current.version,
                "from_status": current.status.value,
                "to_status": current.status.value,
                "is_default": False,
            },
        )
        _validate_event(session, event)
        current.is_default = False
        record_event(session, event)
        return current
    profile = _lock_profile(session, _uuid(profile_id, "profile_id"))
    if profile.agent_id != agent.id:
        raise ModelProfileError("The model profile does not belong to this agent")
    if profile.status != ProfileStatus.ACTIVE:
        raise ModelProfileError("Only an active model profile can be the default")
    if profile.is_default:
        return profile
    _retire_previous_default(
        session,
        agent_id=agent.id,
        except_id=profile.id,
        occurred_at=occurred,
        actor_type=actor_type_value,
        actor_id=actor_id_value,
        causation_id=causation_id,
        replaced_by=profile.id,
    )
    event = _event(
        event_type="agent.model_profile.status_changed",
        occurred_at=occurred,
        actor_type=actor_type_value,
        actor_id=actor_id_value,
        subject_id=profile.id,
        causation_id=causation_id,
        payload={
            "profile_key": profile.profile_key,
            "version": profile.version,
            "from_status": profile.status.value,
            "to_status": profile.status.value,
            "is_default": True,
        },
    )
    _validate_event(session, event)
    profile.is_default = True
    record_event(session, event)
    return profile


def get_model_profile(session: Session, profile_id: uuid.UUID) -> AgentModelProfile | None:
    statement = (
        select(AgentModelProfile)
        .options(joinedload(AgentModelProfile.agent))
        .where(AgentModelProfile.id == profile_id)
    )
    return session.scalars(statement).unique().one_or_none()


def list_model_profiles(
    session: Session,
    *,
    agent_id: uuid.UUID | None = None,
    provider_key: str | None = None,
    status: ProfileStatus | None = None,
    profile_key: str | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> Sequence[AgentModelProfile]:
    statement = select(AgentModelProfile).options(joinedload(AgentModelProfile.agent))
    if agent_id is not None:
        statement = statement.where(AgentModelProfile.agent_id == agent_id)
    if provider_key is not None:
        statement = statement.where(AgentModelProfile.provider_key == provider_key)
    if status is not None:
        statement = statement.where(AgentModelProfile.status == status)
    if profile_key is not None:
        statement = statement.where(AgentModelProfile.profile_key == profile_key)
    statement = statement.order_by(
        AgentModelProfile.profile_key,
        AgentModelProfile.version,
        AgentModelProfile.id,
    )
    statement = statement.offset(offset)
    if limit is not None:
        statement = statement.limit(limit)
    return session.scalars(statement).unique().all()


def _insert_profile(
    session: Session,
    *,
    agent: Agent,
    profile_key: str,
    version: int,
    provider_key: str,
    model_key: str,
    display_name: str,
    description: str | None,
    configuration: dict,
    occurred_at: object,
    actor_type: object,
    actor_id: object,
    causation_id: object,
    event_type: str,
    extra_payload: dict,
) -> AgentModelProfile:
    actor_type_value, actor_id_value, occurred = _actor(session, actor_type, actor_id, occurred_at)
    profile_id = uuid.uuid4()
    event = _event(
        event_type=event_type,
        occurred_at=occurred,
        actor_type=actor_type_value,
        actor_id=actor_id_value,
        subject_id=profile_id,
        causation_id=causation_id,
        payload={
            "profile_key": profile_key,
            "version": version,
            "provider_key": provider_key,
            "model_key": model_key,
            "status": ProfileStatus.DRAFT.value,
            **extra_payload,
        },
    )
    _validate_event(session, event)
    profile = AgentModelProfile(
        id=profile_id,
        agent_id=agent.id,
        profile_key=profile_key,
        version=version,
        provider_key=provider_key,
        model_key=model_key,
        display_name=display_name,
        description=description,
        configuration=configuration,
        status=ProfileStatus.DRAFT,
        is_default=False,
    )
    session.add(profile)
    try:
        record_event(session, event)
    except IntegrityError as exc:
        _raise_profile_conflict(exc)
    return profile


def _retire_previous_default(
    session: Session,
    *,
    agent_id: uuid.UUID,
    except_id: uuid.UUID,
    occurred_at: datetime,
    actor_type: ActorType,
    actor_id: str | None,
    causation_id: object,
    replaced_by: uuid.UUID,
) -> None:
    current_id = _active_default_id(session, agent_id)
    if current_id is None or current_id == except_id:
        return
    current = _lock_profile(session, current_id)
    event = _event(
        event_type="agent.model_profile.status_changed",
        occurred_at=occurred_at,
        actor_type=actor_type,
        actor_id=actor_id,
        subject_id=current.id,
        causation_id=causation_id,
        payload={
            "profile_key": current.profile_key,
            "version": current.version,
            "from_status": current.status.value,
            "to_status": current.status.value,
            "is_default": False,
            "replaced_by": str(replaced_by),
        },
    )
    _validate_event(session, event)
    current.is_default = False
    try:
        record_event(session, event)
    except IntegrityError as exc:
        _raise_profile_conflict(exc)


def _active_default_id(session: Session, agent_id: uuid.UUID) -> uuid.UUID | None:
    return session.scalar(
        select(AgentModelProfile.id).where(
            AgentModelProfile.agent_id == agent_id,
            AgentModelProfile.status == ProfileStatus.ACTIVE,
            AgentModelProfile.is_default.is_(True),
        )
    )


def _other_active_id(session: Session, agent_id: uuid.UUID, profile_id: uuid.UUID) -> uuid.UUID | None:
    return session.scalar(
        select(AgentModelProfile.id).where(
            AgentModelProfile.agent_id == agent_id,
            AgentModelProfile.status == ProfileStatus.ACTIVE,
            AgentModelProfile.id != profile_id,
        )
    )


_PROFILE_UNIQUE_CONSTRAINTS = frozenset(
    {
        "uq_agent_model_profiles_active_key",
        "uq_agent_model_profiles_default",
        "uq_agent_model_profiles_agent_key_version",
    }
)


def _raise_profile_conflict(exc: IntegrityError) -> None:
    constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
    if constraint in _PROFILE_UNIQUE_CONSTRAINTS:
        raise ModelProfileError("The model profile conflicts with an existing row") from exc
    raise


def _lock_agent(session: Session, agent_id: uuid.UUID) -> Agent:
    agent = session.scalar(
        select(Agent)
        .where(Agent.id == agent_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if agent is None:
        raise ModelProfileError("Agent not found")
    return agent


def _lock_profile(session: Session, profile_id: uuid.UUID) -> AgentModelProfile:
    profile = session.scalar(
        select(AgentModelProfile)
        .where(AgentModelProfile.id == profile_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if profile is None:
        raise ModelProfileError("Model profile not found")
    return profile


def _require_configurable_agent(agent: Agent) -> None:
    if agent.status in {AgentStatus.DISABLED, AgentStatus.ARCHIVED}:
        raise ModelProfileError("A disabled or archived agent cannot receive a model profile")


def _provider_key(value: object) -> str:
    if not isinstance(value, str) or not _SLUG_PATTERN.fullmatch(value) or len(value) > 80:
        raise ModelProfileError("provider_key must be a lowercase hyphenated identifier")
    try:
        get_provider(value)
    except ProviderConfigurationError as exc:
        raise ModelProfileError("The provider is not registered") from exc
    return value


def _event(
    *,
    event_type: str,
    occurred_at: datetime,
    actor_type: ActorType,
    actor_id: str | None,
    subject_id: uuid.UUID,
    causation_id: object,
    payload: dict,
) -> EventDraft:
    return EventDraft(
        event_type=event_type,
        schema_version=1,
        occurred_at=occurred_at,
        actor_type=actor_type,
        actor_id=actor_id,
        subject_type="agent_model_profile",
        subject_id=subject_id,
        causation_id=causation_id,
        payload=payload,
    )


def _validate_event(session: Session, draft: EventDraft) -> None:
    try:
        validated = validate_event_input(draft)
    except EventRecordError as exc:
        raise ModelProfileError(str(exc)) from exc
    if (
        validated.causation_id is not None
        and session.get(ResearchEvent, validated.causation_id) is None
    ):
        raise ModelProfileError("The causation reference does not exist")


def _actor(
    session: Session,
    actor_type: object,
    actor_id: object,
    occurred_at: object,
) -> tuple[ActorType, str | None, datetime]:
    try:
        validated = validate_event_input(
            EventDraft(
                event_type="agent.model_profile.created",
                schema_version=1,
                occurred_at=occurred_at,
                actor_type=actor_type,
                actor_id=actor_id,
                subject_type="agent_model_profile",
                payload={},
            )
        )
    except EventRecordError as exc:
        raise ModelProfileError(str(exc)) from exc
    if validated.actor_type == ActorType.AGENT:
        if validated.actor_id is None:
            raise ModelProfileError("A registered agent actor requires an id")
        try:
            agent_uuid = uuid.UUID(validated.actor_id)
        except ValueError as exc:
            raise ModelProfileError("A registered agent actor id must be a UUID string") from exc
        actor = session.get(Agent, agent_uuid)
        if actor is None:
            raise ModelProfileError("The acting agent is not registered")
        if actor.status != AgentStatus.ACTIVE:
            raise ModelProfileError("The acting agent is not active")
        return validated.actor_type, str(agent_uuid), validated.occurred_at
    return validated.actor_type, validated.actor_id, validated.occurred_at


def _profile_key(value: object) -> str:
    if not isinstance(value, str) or not _SLUG_PATTERN.fullmatch(value) or len(value) > 80:
        raise ModelProfileError("profile_key must be a lowercase hyphenated identifier")
    return value


def _role_key(value: object) -> str:
    if not isinstance(value, str) or not _SLUG_PATTERN.fullmatch(value) or len(value) > 80:
        raise ModelProfileError("role_key must be a lowercase hyphenated identifier")
    return value


def _model_key(value: object) -> str:
    if not isinstance(value, str) or not _MODEL_KEY_PATTERN.fullmatch(value):
        raise ModelProfileError("model_key must be a single identifier")
    return value


def _version(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ModelProfileError("version must be a positive integer")
    return value


def _profile_status(value: object) -> ProfileStatus:
    if isinstance(value, ProfileStatus):
        return value
    if isinstance(value, str):
        try:
            return ProfileStatus(value)
        except ValueError:
            pass
    raise ModelProfileError("profile status is not recognized")


def _required_text(value: object, field: str, limit: int) -> str:
    if not isinstance(value, str) or value == "" or value.strip() != value or len(value) > limit:
        raise ModelProfileError(f"{field} must be a non-empty string")
    return value


def _optional_text(value: object, field: str, limit: int) -> str | None:
    if value is None:
        return None
    return _required_text(value, field, limit)


def _configuration(value: object) -> dict:
    if value is None:
        return {}
    return public_configuration(value)


def _uuid(value: object, field: str) -> uuid.UUID:
    if not isinstance(value, uuid.UUID):
        raise ModelProfileError(f"{field} must be a UUID")
    return value
