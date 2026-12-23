import re
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session, joinedload, selectinload

from app.application.events import record_event
from app.domain.agents import (
    SYSTEM_AGENT_SLUGS,
    AgentOrigin,
    AgentRegistryError,
    AgentStatus,
    AgentType,
    RoleStatus,
    assert_agent_status,
    assert_role_can_be_deprecated,
    default_role_definitions,
)
from app.domain.events import ActorType, EventDraft, EventRecordError, validate_event_input
from app.infrastructure.models import Agent, AgentRole, AgentRoleAssignment, ResearchEvent

_SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


@dataclass(frozen=True, slots=True)
class AgentDraft:
    slug: object
    display_name: object
    agent_type: object
    occurred_at: object
    actor_type: object
    description: object = None
    origin: object = AgentOrigin.LABORATORY
    actor_id: object = None
    causation_id: object = None


@dataclass(frozen=True, slots=True)
class AgentUpdate:
    agent_id: object
    occurred_at: object
    actor_type: object
    display_name: object = None
    description: object = None
    actor_id: object = None
    causation_id: object = None


@dataclass(frozen=True, slots=True)
class AgentStatusChange:
    agent_id: object
    status: object
    occurred_at: object
    actor_type: object
    actor_id: object = None
    causation_id: object = None


@dataclass(frozen=True, slots=True)
class RoleVersionDraft:
    role_key: object
    version: object
    title: object
    description: object
    responsibilities: object
    constraints: object
    occurred_at: object
    actor_type: object
    status: object = RoleStatus.DRAFT
    actor_id: object = None
    causation_id: object = None


@dataclass(frozen=True, slots=True)
class RoleDeprecation:
    role_id: object
    occurred_at: object
    actor_type: object
    actor_id: object = None
    causation_id: object = None


@dataclass(frozen=True, slots=True)
class AssignmentDraft:
    agent_id: object
    role_id: object
    occurred_at: object
    actor_type: object
    actor_id: object = None
    causation_id: object = None


@dataclass(frozen=True, slots=True)
class RevocationDraft:
    assignment_id: object
    occurred_at: object
    actor_type: object
    actor_id: object = None
    causation_id: object = None


def ensure_default_roles(session: Session) -> None:
    """Insert missing default role versions. Never updates an existing definition."""

    for role in default_role_definitions():
        session.execute(
            pg_insert(AgentRole)
            .values(
                id=role["id"],
                role_key=role["role_key"],
                version=role["version"],
                title=role["title"],
                description=role["description"],
                responsibilities=role["responsibilities"],
                constraints=role["constraints"],
                status=role["status"],
            )
            .on_conflict_do_nothing(constraint="uq_agent_roles_key_version")
        )
    session.flush()


def register_agent(session: Session, draft: AgentDraft) -> Agent:
    slug = _slug(draft.slug)
    origin = _agent_origin(draft.origin)
    if origin == AgentOrigin.LABORATORY and slug in SYSTEM_AGENT_SLUGS:
        raise AgentRegistryError("This slug is reserved for a system agent")
    if origin == AgentOrigin.SYSTEM and slug not in SYSTEM_AGENT_SLUGS:
        raise AgentRegistryError("A system agent must use a reserved demonstration slug")
    if session.scalar(select(Agent.id).where(Agent.slug == slug)) is not None:
        raise AgentRegistryError("An agent with this slug already exists")
    agent_id = uuid.uuid4()
    actor_type, actor_id, occurred_at = _actor(session, draft.actor_type, draft.actor_id, draft.occurred_at)
    event = _event(
        event_type="agent.agent.registered",
        occurred_at=occurred_at,
        actor_type=actor_type,
        actor_id=actor_id,
        subject_type="agent",
        subject_id=agent_id,
        causation_id=draft.causation_id,
        payload={
            "slug": slug,
            "agent_type": _agent_type(draft.agent_type).value,
            "origin": origin.value,
            "status": AgentStatus.DRAFT.value,
        },
    )
    _validate_event(session, event)
    agent = Agent(
        id=agent_id,
        slug=slug,
        display_name=_required_text(draft.display_name, "display_name", 200),
        description=_optional_text(draft.description, "description", 8000),
        agent_type=_agent_type(draft.agent_type),
        origin=origin,
        status=AgentStatus.DRAFT,
    )
    session.add(agent)
    record_event(session, event)
    return agent


def update_agent(session: Session, draft: AgentUpdate) -> Agent:
    agent = _lock_agent(session, _uuid(draft.agent_id, "agent_id"))
    actor_type, actor_id, occurred_at = _actor(
        session,
        draft.actor_type,
        draft.actor_id,
        draft.occurred_at,
    )
    display_name = agent.display_name
    description = agent.description
    changed: list[str] = []
    if draft.display_name is not None:
        display_name = _required_text(draft.display_name, "display_name", 200)
        changed.append("display_name")
    if draft.description is not None:
        description = _optional_text(draft.description, "description", 8000)
        changed.append("description")
    if not changed:
        raise AgentRegistryError("An agent update must name a field")
    event = _event(
        event_type="agent.agent.updated",
        occurred_at=occurred_at,
        actor_type=actor_type,
        actor_id=actor_id,
        subject_type="agent",
        subject_id=agent.id,
        causation_id=draft.causation_id,
        payload={"fields": changed},
    )
    _validate_event(session, event)
    agent.display_name = display_name
    agent.description = description
    record_event(session, event)
    return agent


def change_agent_status(session: Session, draft: AgentStatusChange) -> Agent:
    agent = _lock_agent(session, _uuid(draft.agent_id, "agent_id"))
    target = _agent_status(draft.status)
    assert_agent_status(agent.status, target)
    actor_type, actor_id, occurred_at = _actor(session, draft.actor_type, draft.actor_id, draft.occurred_at)
    event = _event(
        event_type="agent.agent.status_changed",
        occurred_at=occurred_at,
        actor_type=actor_type,
        actor_id=actor_id,
        subject_type="agent",
        subject_id=agent.id,
        causation_id=draft.causation_id,
        payload={"from_status": agent.status.value, "to_status": target.value},
    )
    _validate_event(session, event)
    agent.status = target
    record_event(session, event)
    return agent


def create_role_version(session: Session, draft: RoleVersionDraft) -> AgentRole:
    role_key = _role_key(draft.role_key)
    version = _version(draft.version)
    if (
        session.scalar(
            select(AgentRole.id).where(AgentRole.role_key == role_key, AgentRole.version == version)
        )
        is not None
    ):
        raise AgentRegistryError("This role version already exists")
    role_id = uuid.uuid4()
    status = _role_status(draft.status)
    if status == RoleStatus.DEPRECATED:
        raise AgentRegistryError("A new role version cannot start deprecated")
    actor_type, actor_id, occurred_at = _actor(session, draft.actor_type, draft.actor_id, draft.occurred_at)
    event = _event(
        event_type="agent.role.created",
        occurred_at=occurred_at,
        actor_type=actor_type,
        actor_id=actor_id,
        subject_type="agent_role",
        subject_id=role_id,
        causation_id=draft.causation_id,
        payload={"role_key": role_key, "version": version, "status": status.value},
    )
    _validate_event(session, event)
    role = AgentRole(
        id=role_id,
        role_key=role_key,
        version=version,
        title=_required_text(draft.title, "title", 200),
        description=_required_text(draft.description, "description", 8000),
        responsibilities=_string_list(draft.responsibilities, "responsibilities"),
        constraints=_string_list(draft.constraints, "constraints"),
        status=status,
    )
    session.add(role)
    record_event(session, event)
    return role


def deprecate_role_version(session: Session, draft: RoleDeprecation) -> AgentRole:
    """Change only the status of a role version. Definition fields stay immutable."""

    role = _lock_role(session, _uuid(draft.role_id, "role_id"))
    assert_role_can_be_deprecated(role.status)
    actor_type, actor_id, occurred_at = _actor(session, draft.actor_type, draft.actor_id, draft.occurred_at)
    event = _event(
        event_type="agent.role.status_changed",
        occurred_at=occurred_at,
        actor_type=actor_type,
        actor_id=actor_id,
        subject_type="agent_role",
        subject_id=role.id,
        causation_id=draft.causation_id,
        payload={
            "role_key": role.role_key,
            "version": role.version,
            "from_status": role.status.value,
            "to_status": RoleStatus.DEPRECATED.value,
        },
    )
    _validate_event(session, event)
    role.status = RoleStatus.DEPRECATED
    record_event(session, event)
    return role


def assign_role(session: Session, draft: AssignmentDraft) -> AgentRoleAssignment:
    agent = _lock_agent(session, _uuid(draft.agent_id, "agent_id"))
    role = _lock_role(session, _uuid(draft.role_id, "role_id"))
    if agent.status in {AgentStatus.DISABLED, AgentStatus.ARCHIVED}:
        raise AgentRegistryError("A disabled or archived agent cannot receive a role")
    if role.status == RoleStatus.DEPRECATED:
        raise AgentRegistryError("A deprecated role version cannot be assigned")
    existing = session.scalar(
        select(AgentRoleAssignment.id).where(
            AgentRoleAssignment.agent_id == agent.id,
            AgentRoleAssignment.role_id == role.id,
            AgentRoleAssignment.revoked_at.is_(None),
        )
    )
    if existing is not None:
        raise AgentRegistryError("This role version is already assigned to the agent")
    actor_type, actor_id, occurred_at = _actor(session, draft.actor_type, draft.actor_id, draft.occurred_at)
    assignment_id = uuid.uuid4()
    event = _event(
        event_type="agent.role.assignment_created",
        occurred_at=occurred_at,
        actor_type=actor_type,
        actor_id=actor_id,
        subject_type="agent_role_assignment",
        subject_id=assignment_id,
        causation_id=draft.causation_id,
        payload={
            "agent_id": str(agent.id),
            "role_id": str(role.id),
            "role_key": role.role_key,
            "version": role.version,
        },
    )
    _validate_event(session, event)
    assignment = AgentRoleAssignment(
        id=assignment_id,
        agent_id=agent.id,
        role_id=role.id,
        assigned_at=occurred_at,
        assigned_by_type=actor_type,
        assigned_by_id=actor_id,
    )
    session.add(assignment)
    record_event(session, event)
    return assignment


def revoke_assignment(session: Session, draft: RevocationDraft) -> AgentRoleAssignment:
    assignment = session.scalar(
        select(AgentRoleAssignment)
        .where(AgentRoleAssignment.id == _uuid(draft.assignment_id, "assignment_id"))
        .with_for_update(of=AgentRoleAssignment)
        .execution_options(populate_existing=True)
    )
    if assignment is None:
        raise AgentRegistryError("Role assignment not found")
    if assignment.revoked_at is not None:
        raise AgentRegistryError("This role assignment is already revoked")
    actor_type, actor_id, occurred_at = _actor(session, draft.actor_type, draft.actor_id, draft.occurred_at)
    if occurred_at < assignment.assigned_at:
        raise AgentRegistryError("Revocation cannot be earlier than the assignment")
    event = _event(
        event_type="agent.role.assignment_revoked",
        occurred_at=occurred_at,
        actor_type=actor_type,
        actor_id=actor_id,
        subject_type="agent_role_assignment",
        subject_id=assignment.id,
        causation_id=draft.causation_id,
        payload={
            "agent_id": str(assignment.agent_id),
            "role_id": str(assignment.role_id),
            "role_key": assignment.role.role_key,
            "version": assignment.role.version,
        },
    )
    _validate_event(session, event)
    assignment.revoked_at = occurred_at
    record_event(session, event)
    return assignment


def get_agent(session: Session, agent_id: uuid.UUID) -> Agent | None:
    statement = (
        select(Agent)
        .options(
            selectinload(Agent.assignments).joinedload(AgentRoleAssignment.role),
            selectinload(Agent.model_profiles),
        )
        .where(Agent.id == agent_id)
    )
    return session.scalars(statement).unique().one_or_none()


def list_agents(
    session: Session,
    *,
    agent_type: AgentType | None = None,
    status: AgentStatus | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> Sequence[Agent]:
    statement = select(Agent).options(
        selectinload(Agent.assignments).joinedload(AgentRoleAssignment.role),
        selectinload(Agent.model_profiles),
    )
    if agent_type is not None:
        statement = statement.where(Agent.agent_type == agent_type)
    if status is not None:
        statement = statement.where(Agent.status == status)
    statement = statement.order_by(Agent.display_name, Agent.slug)
    statement = statement.offset(offset)
    if limit is not None:
        statement = statement.limit(limit)
    return session.scalars(statement).unique().all()


def create_managed_agent(
    session: Session,
    *,
    display_name: object,
    description: object,
    role_id: object,
    occurred_at: object,
    actor_type: object,
    actor_id: object = None,
    slug: object = None,
    model_profile_id: object = None,
) -> Agent:
    name = _required_text(display_name, "display_name", 200)
    chosen_slug = _unique_slug(session, slug if slug is not None else slug_from_display_name(name))
    agent = register_agent(
        session,
        AgentDraft(
            slug=chosen_slug,
            display_name=name,
            agent_type=AgentType.INTERNAL,
            description=description,
            origin=AgentOrigin.LABORATORY,
            occurred_at=occurred_at,
            actor_type=actor_type,
            actor_id=actor_id,
        ),
    )
    assign_role(
        session,
        AssignmentDraft(
            agent_id=agent.id,
            role_id=role_id,
            occurred_at=occurred_at,
            actor_type=actor_type,
            actor_id=actor_id,
        ),
    )
    change_agent_status(
        session,
        AgentStatusChange(
            agent_id=agent.id,
            status=AgentStatus.ACTIVE,
            occurred_at=occurred_at,
            actor_type=actor_type,
            actor_id=actor_id,
        ),
    )
    if model_profile_id is not None:
        from app.application.model_profiles import assign_default_profile
        from app.domain.model_profiles import ModelProfileError

        try:
            assign_default_profile(
                session,
                agent_id=agent.id,
                profile_id=model_profile_id,
                occurred_at=occurred_at,
                actor_type=actor_type,
                actor_id=actor_id,
            )
        except ModelProfileError as exc:
            raise AgentRegistryError(str(exc)) from exc
    session.refresh(agent)
    loaded = get_agent(session, agent.id)
    if loaded is None:
        raise AgentRegistryError("Agent not found")
    return loaded


def update_managed_agent(
    session: Session,
    *,
    agent_id: object,
    occurred_at: object,
    actor_type: object,
    actor_id: object = None,
    display_name: object = None,
    description: object = None,
    role_id: object = None,
    model_profile_id: object = None,
    profile_specified: bool = False,
) -> Agent:
    agent = _lock_agent(session, _uuid(agent_id, "agent_id"))
    assert_laboratory_agent(agent)
    if display_name is not None or description is not None:
        update_agent(
            session,
            AgentUpdate(
                agent_id=agent.id,
                display_name=display_name,
                description=description,
                occurred_at=occurred_at,
                actor_type=actor_type,
                actor_id=actor_id,
            ),
        )
    if role_id is not None:
        _replace_active_role(
            session,
            agent=agent,
            role_id=role_id,
            occurred_at=occurred_at,
            actor_type=actor_type,
            actor_id=actor_id,
        )
    if profile_specified:
        from app.application.model_profiles import assign_default_profile
        from app.domain.model_profiles import ModelProfileError

        try:
            assign_default_profile(
                session,
                agent_id=agent.id,
                profile_id=model_profile_id,
                occurred_at=occurred_at,
                actor_type=actor_type,
                actor_id=actor_id,
            )
        except ModelProfileError as exc:
            raise AgentRegistryError(str(exc)) from exc
    loaded = get_agent(session, agent.id)
    if loaded is None:
        raise AgentRegistryError("Agent not found")
    return loaded


def change_managed_agent_status(
    session: Session,
    *,
    agent_id: object,
    status: object,
    occurred_at: object,
    actor_type: object,
    actor_id: object = None,
) -> Agent:
    agent = _lock_agent(session, _uuid(agent_id, "agent_id"))
    assert_laboratory_agent(agent)
    change_agent_status(
        session,
        AgentStatusChange(
            agent_id=agent.id,
            status=status,
            occurred_at=occurred_at,
            actor_type=actor_type,
            actor_id=actor_id,
        ),
    )
    loaded = get_agent(session, agent.id)
    if loaded is None:
        raise AgentRegistryError("Agent not found")
    return loaded


def _replace_active_role(
    session: Session,
    *,
    agent: Agent,
    role_id: object,
    occurred_at: object,
    actor_type: object,
    actor_id: object,
) -> None:
    target_role_id = _uuid(role_id, "role_id")
    active = list(
        session.scalars(
            select(AgentRoleAssignment).where(
                AgentRoleAssignment.agent_id == agent.id,
                AgentRoleAssignment.revoked_at.is_(None),
            )
        ).all()
    )
    if len(active) == 1 and active[0].role_id == target_role_id:
        return
    for assignment in active:
        revoke_assignment(
            session,
            RevocationDraft(
                assignment_id=assignment.id,
                occurred_at=occurred_at,
                actor_type=actor_type,
                actor_id=actor_id,
            ),
        )
    assign_role(
        session,
        AssignmentDraft(
            agent_id=agent.id,
            role_id=target_role_id,
            occurred_at=occurred_at,
            actor_type=actor_type,
            actor_id=actor_id,
        ),
    )


def _unique_slug(session: Session, value: object) -> str:
    base = _slug(value)
    candidate = base
    suffix = 2
    while session.scalar(select(Agent.id).where(Agent.slug == candidate)) is not None:
        tail = f"-{suffix}"
        candidate = f"{base[: 120 - len(tail)]}{tail}"
        suffix += 1
    return candidate


def get_role(session: Session, role_id: uuid.UUID) -> AgentRole | None:
    statement = (
        select(AgentRole)
        .options(selectinload(AgentRole.assignments).joinedload(AgentRoleAssignment.agent))
        .where(AgentRole.id == role_id)
    )
    return session.scalars(statement).unique().one_or_none()


def list_roles(
    session: Session,
    *,
    role_key: str | None = None,
    status: RoleStatus | None = None,
    version: int | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> Sequence[AgentRole]:
    statement = select(AgentRole).options(
        selectinload(AgentRole.assignments).joinedload(AgentRoleAssignment.agent)
    )
    if role_key is not None:
        statement = statement.where(AgentRole.role_key == role_key)
    if status is not None:
        statement = statement.where(AgentRole.status == status)
    if version is not None:
        statement = statement.where(AgentRole.version == version)
    statement = statement.order_by(AgentRole.role_key, AgentRole.version)
    statement = statement.offset(offset)
    if limit is not None:
        statement = statement.limit(limit)
    return session.scalars(statement).unique().all()


def _lock_agent(session: Session, agent_id: uuid.UUID) -> Agent:
    agent = session.scalar(
        select(Agent)
        .where(Agent.id == agent_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if agent is None:
        raise AgentRegistryError("Agent not found")
    return agent


def _lock_role(session: Session, role_id: uuid.UUID) -> AgentRole:
    role = session.scalar(
        select(AgentRole)
        .where(AgentRole.id == role_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if role is None:
        raise AgentRegistryError("Agent role not found")
    return role


def _actor(
    session: Session,
    actor_type: object,
    actor_id: object,
    occurred_at: object,
) -> tuple[ActorType, str | None, datetime]:
    try:
        validated = validate_event_input(
            EventDraft(
                event_type="agent.agent.registered",
                schema_version=1,
                occurred_at=occurred_at,
                actor_type=actor_type,
                actor_id=actor_id,
                subject_type="agent",
                payload={},
            )
        )
    except EventRecordError as exc:
        raise AgentRegistryError(str(exc)) from exc
    if validated.actor_type == ActorType.AGENT:
        if validated.actor_id is None:
            raise AgentRegistryError("A registered agent actor requires an id")
        try:
            agent_uuid = uuid.UUID(validated.actor_id)
        except ValueError as exc:
            raise AgentRegistryError("A registered agent actor id must be a UUID string") from exc
        actor = session.get(Agent, agent_uuid)
        if actor is None:
            raise AgentRegistryError("The acting agent is not registered")
        if actor.status != AgentStatus.ACTIVE:
            raise AgentRegistryError("The acting agent is not active")
        return validated.actor_type, str(agent_uuid), validated.occurred_at
    return validated.actor_type, validated.actor_id, validated.occurred_at


def _event(
    *,
    event_type: str,
    occurred_at: datetime,
    actor_type: ActorType,
    actor_id: str | None,
    subject_type: str,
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
        subject_type=subject_type,
        subject_id=subject_id,
        causation_id=causation_id,
        payload=payload,
    )


def _validate_event(session: Session, draft: EventDraft) -> None:
    try:
        validated = validate_event_input(draft)
    except EventRecordError as exc:
        raise AgentRegistryError(str(exc)) from exc
    if (
        validated.causation_id is not None
        and session.get(ResearchEvent, validated.causation_id) is None
    ):
        raise AgentRegistryError("The causation reference does not exist")


def _slug(value: object) -> str:
    if not isinstance(value, str) or not _SLUG_PATTERN.fullmatch(value) or len(value) > 120:
        raise AgentRegistryError("slug must be a lowercase hyphenated identifier")
    return value


def _role_key(value: object) -> str:
    if not isinstance(value, str) or not _SLUG_PATTERN.fullmatch(value) or len(value) > 80:
        raise AgentRegistryError("role_key must be a lowercase hyphenated identifier")
    return value


def _version(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise AgentRegistryError("version must be a positive integer")
    return value


def assert_laboratory_agent(agent: Agent) -> None:
    if agent.origin == AgentOrigin.SYSTEM:
        raise AgentRegistryError("A system agent cannot be changed through laboratory management")


def slug_from_display_name(display_name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", display_name.lower()).strip("-")
    if not slug:
        raise AgentRegistryError("display_name must produce a usable slug")
    return slug[:120].strip("-")


def _agent_origin(value: object) -> AgentOrigin:
    if isinstance(value, AgentOrigin):
        return value
    if isinstance(value, str):
        try:
            return AgentOrigin(value)
        except ValueError:
            pass
    raise AgentRegistryError("agent origin is not recognized")


def _agent_type(value: object) -> AgentType:
    if isinstance(value, AgentType):
        return value
    if isinstance(value, str):
        try:
            return AgentType(value)
        except ValueError:
            pass
    raise AgentRegistryError("agent_type is not recognized")


def _agent_status(value: object) -> AgentStatus:
    if isinstance(value, AgentStatus):
        return value
    if isinstance(value, str):
        try:
            return AgentStatus(value)
        except ValueError:
            pass
    raise AgentRegistryError("agent status is not recognized")


def _role_status(value: object) -> RoleStatus:
    if isinstance(value, RoleStatus):
        return value
    if isinstance(value, str):
        try:
            return RoleStatus(value)
        except ValueError:
            pass
    raise AgentRegistryError("role status is not recognized")


def _required_text(value: object, field: str, limit: int) -> str:
    if not isinstance(value, str) or value == "" or value.strip() != value or len(value) > limit:
        raise AgentRegistryError(f"{field} must be a non-empty string")
    return value


def _optional_text(value: object, field: str, limit: int) -> str | None:
    if value is None:
        return None
    return _required_text(value, field, limit)


def _string_list(value: object, field: str) -> list[str]:
    if not isinstance(value, list):
        raise AgentRegistryError(f"{field} must be an array of strings")
    if len(value) > 50:
        raise AgentRegistryError(f"{field} must be an array of strings")
    items: list[str] = []
    for item in value:
        items.append(_required_text(item, field, 500))
    return items


def _uuid(value: object, field: str) -> uuid.UUID:
    if not isinstance(value, uuid.UUID):
        raise AgentRegistryError(f"{field} must be a UUID")
    return value
