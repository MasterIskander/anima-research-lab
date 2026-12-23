import uuid
from enum import StrEnum


class AgentType(StrEnum):
    INTERNAL = "internal"
    EXTERNAL = "external"


class AgentOrigin(StrEnum):
    SYSTEM = "system"
    LABORATORY = "laboratory"


SYSTEM_AGENT_SLUGS = frozenset(
    {
        "sentience-explorer",
        "sentience-analyst",
        "sentience-critic",
        "sentience-synthesizer",
    }
)


class AgentStatus(StrEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    DISABLED = "disabled"
    ARCHIVED = "archived"


class RoleStatus(StrEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    DEPRECATED = "deprecated"


class AgentRegistryError(ValueError):
    """The agent registry rejected an operation."""


ROLE_NAMESPACE = uuid.UUID("6f1c2a44-91d0-4b8e-9c33-1a0e5d7b2c10")

_AGENT_TRANSITIONS = {
    AgentStatus.DRAFT: frozenset({AgentStatus.ACTIVE, AgentStatus.ARCHIVED}),
    AgentStatus.ACTIVE: frozenset({AgentStatus.DISABLED, AgentStatus.ARCHIVED}),
    AgentStatus.DISABLED: frozenset({AgentStatus.ACTIVE, AgentStatus.ARCHIVED}),
    AgentStatus.ARCHIVED: frozenset(),
}

_ROLE_DEFINITIONS = (
    (
        "coordinator",
        "Coordinator",
        "Organizes the research workflow and coordinates tasks among registered roles.",
        [
            "Organize the sequence of research work.",
            "Coordinate the roles taking part in a run.",
        ],
        [
            "Does not decide whether a claim is true.",
            "Does not grant permission to execute code or spend funds.",
        ],
    ),
    (
        "explorer",
        "Explorer",
        "Searches for relevant sources, observations, and research directions.",
        [
            "Look for sources and observations relevant to a question.",
            "Record where a direction came from.",
        ],
        [
            "Does not treat a found source as proof.",
            "Does not alter claim or evidence status.",
        ],
    ),
    (
        "analyst",
        "Analyst",
        "Examines evidence and develops structured interpretations.",
        [
            "Examine registered evidence.",
            "State interpretations as interpretations.",
        ],
        [
            "Does not convert an interpretation into a truth score.",
            "Does not hide contradictory evidence.",
        ],
    ),
    (
        "critic",
        "Critic",
        "Challenges assumptions, methods, and conclusions.",
        [
            "Challenge assumptions and methods.",
            "State the criticism separately from the claim.",
        ],
        [
            "A criticism is not itself a verdict.",
            "Does not delete the material it challenges.",
        ],
    ),
    (
        "synthesizer",
        "Synthesizer",
        "Produces a structured synthesis from reviewed research material.",
        [
            "Assemble reviewed material into a structured account.",
            "Keep uncertainties visible.",
        ],
        [
            "A synthesis is not a decision that the question is settled.",
            "Does not drop limitations to make the account smoother.",
        ],
    ),
)


def default_role_id(role_key: str) -> uuid.UUID:
    return uuid.uuid5(ROLE_NAMESPACE, f"anima-agent-role:{role_key}:1")


def default_role_definitions() -> tuple[dict, ...]:
    return tuple(
        {
            "id": default_role_id(role_key),
            "role_key": role_key,
            "version": 1,
            "title": title,
            "description": description,
            "responsibilities": responsibilities,
            "constraints": constraints,
            "status": RoleStatus.ACTIVE,
        }
        for role_key, title, description, responsibilities, constraints in _ROLE_DEFINITIONS
    )


def assert_agent_status(current: AgentStatus, target: AgentStatus) -> None:
    if target not in _AGENT_TRANSITIONS[current]:
        raise AgentRegistryError(
            f"An agent in status {current.value} cannot change to {target.value}"
        )


def assert_role_can_be_deprecated(current: RoleStatus) -> None:
    if current == RoleStatus.DEPRECATED:
        raise AgentRegistryError("This role version is already deprecated")
