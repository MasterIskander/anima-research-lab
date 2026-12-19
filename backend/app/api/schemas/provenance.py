from typing import Literal

from pydantic import BaseModel, ConfigDict


class ProvenanceModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


ProvenanceKind = Literal[
    "SOURCE_DATA",
    "SCENARIO_ASSUMPTION",
    "AGENT_ARGUMENT",
    "INTERPRETATION",
    "CRITIQUE",
    "HUMAN_DECISION",
    "UNCLASSIFIED",
]
LinkStatus = Literal["recorded", "not_established"]
SourceStatus = Literal["no_external_sources", "recorded", "not_recorded", "invalid"]


class ProvenanceQuestion(ProvenanceModel):
    id: str
    slug: str
    title: str
    status: Literal["recorded"]


class SourceReference(ProvenanceModel):
    id: str | None = None
    title: str | None = None
    locator: str | None = None
    retrieved_at: str | None = None


class ProvenanceSources(ProvenanceModel):
    status: SourceStatus
    items: list[SourceReference]


class ProvenanceScenario(ProvenanceModel):
    scenario_id: str
    scenario_version: int
    recorded_on: str
    kind: Literal["SCENARIO_ASSUMPTION"]


class ProvenancePosition(ProvenanceModel):
    id: str
    kind: Literal["SCENARIO_ASSUMPTION"]
    key: str
    title: str
    statement: str
    limit: str
    scenario_id: str | None
    scenario_version: int | None
    recorded_on: str | None


class ProvenanceOrigin(ProvenanceModel):
    step_id: str
    sequence: int
    role_key: str
    agent_id: str
    agent_slug: str
    agent_name: str
    role_version: int
    model_profile_id: str
    model_profile_version: int
    provider_key: str
    model_key: str
    scenario_version: int | None


class ProvenanceStatement(ProvenanceModel):
    id: str
    kind: ProvenanceKind
    text: str
    origin: ProvenanceOrigin
    input_position_keys: list[str]
    supports_position: None
    supports_position_status: Literal["not_established"]
    based_on_step_ids: list[str]
    based_on_status: LinkStatus
    target_argument_id: None
    target_status: Literal["not_established"]


class ProvenanceSynthesis(ProvenanceModel):
    id: str
    kind: Literal["INTERPRETATION"]
    text: str
    origin: ProvenanceOrigin
    based_on_step_ids: list[str]
    based_on_status: LinkStatus
    source_references: list[SourceReference]
    findings: list[ProvenanceStatement]


class ProvenanceCounterargument(ProvenanceModel):
    text: str
    step_id: str | None


class ProvenanceConclusion(ProvenanceModel):
    kind: Literal["INTERPRETATION"]
    text: str
    synthesis_id: str | None
    synthesis_status: LinkStatus
    synthesis_reason: str | None
    counterarguments: list[ProvenanceCounterargument]
    source_status: SourceStatus


class ProvenanceDecision(ProvenanceModel):
    kind: Literal["HUMAN_DECISION"]
    decision: str
    reviewer_id: str | None
    reviewer_id_kind: Literal["stored_actor_id"] | None
    identity_verified: Literal[False]
    event_id: str | None
    status: LinkStatus


class ProvenanceResponse(ProvenanceModel):
    run_id: str
    status: str
    question: ProvenanceQuestion
    sources: ProvenanceSources
    scenario: ProvenanceScenario | None
    positions: list[ProvenancePosition]
    arguments: list[ProvenanceStatement]
    critique: list[ProvenanceStatement]
    unclassified: list[ProvenanceStatement]
    synthesis: ProvenanceSynthesis | None
    conclusion: ProvenanceConclusion | None
    human_decision: ProvenanceDecision | None
    gaps: list[str]
    notice: str
