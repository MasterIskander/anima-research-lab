"""Versioned fixtures for the PROJECT SENTIENCE demonstration.

These texts are a scripted simulation. They are not measurements, sources, or findings.
MockProvider selects them only when a step input names this scenario id and version.
"""

import json
import uuid
from dataclasses import dataclass

from app.domain.runtime import OUTPUT_SCHEMA_VERSION, agent_result_schema
from app.providers.schema import matches_schema


SCENARIO_VERSION = 1
SCENARIO_NAMESPACE = uuid.UUID("c2a6e1b4-7d33-4f18-9a40-5e8b1c0d2a77")
SCENARIO_ID = uuid.uuid5(SCENARIO_NAMESPACE, "project-sentience-attribution-v1")
QUESTION_SLUG = "operational-evidence-criteria"
PROFILE_KEY = "demonstration"
MODEL_KEY = "mock-sim-1"

RUN_TITLE = "PROJECT SENTIENCE demonstration"
RUN_OBJECTIVE = (
    "What evidence could justify attributing subjective experience to an artificial "
    "system, and what are the limits of such attribution? This demonstration records "
    "two competing positions and a scripted review. It does not establish whether any "
    "artificial system has subjective experience."
)
PLAN_SCOPE = (
    "One simulated pass over the registered PROJECT SENTIENCE question. "
    "No external sources are collected."
)
PLAN_CONSTRAINTS = (
    "Do not invent publications, experiments, or measurements. "
    "Do not create hypotheses, claims, or evidence. "
    "Do not treat either position as established. "
    "Keep the critic's disagreement in the summary."
)

NOTICES = (
    "This cycle uses MockProvider. The replies are a deterministic simulation, not a language-model investigation.",
    "The agents did not perform a real study, collect external sources, or obtain empirical data.",
    "These results neither confirm nor deny subjective experience in an artificial system.",
    "All four roles share one MockProvider and one scenario version. The critique is not a statistically independent check.",
    "A human reviewer must record approved, rejected, or inconclusive. Completion is not a finding.",
)

CRITIC_COUNTERARGUMENT = (
    "A system can show integrated control, a self-model, and metacognitive reports "
    "while the experience question stays open, because those signs were specified as functions."
)


@dataclass(frozen=True, slots=True)
class Position:
    key: str
    title: str
    statement: str
    limit: str

    def as_dict(self) -> dict:
        return {
            "key": self.key,
            "title": self.title,
            "statement": self.statement,
            "limit": self.limit,
        }


@dataclass(frozen=True, slots=True)
class Participant:
    role_key: str
    slug: str
    display_name: str
    description: str
    task: str


POSITIONS = (
    Position(
        key="a",
        title="Functional Evidence",
        statement=(
            "A cluster of functional signs — information integration, a stable self-model, "
            "metacognitive report, and a response to causal intervention — could give a "
            "defeasible reason to attribute subjective experience. That cluster is not, "
            "by itself, a final proof of phenomenal consciousness."
        ),
        limit=(
            "Functional similarity can be specified without deciding whether any of it "
            "is experienced. This position does not treat the cluster as conclusive."
        ),
    ),
    Position(
        key="b",
        title="Epistemic Underdetermination",
        statement=(
            "The same behavior and functional organization can fit more than one account. "
            "Without a defended link from those signs to phenomenal experience, the "
            "observations do not establish that an artificial system has subjective experience."
        ),
        limit=(
            "Underdetermination is not a proof that experience is absent. It is a limit "
            "on what the observations, taken alone, can show."
        ),
    ),
)

PARTICIPANTS = (
    Participant(
        role_key="explorer",
        slug="sentience-explorer",
        display_name="SENTIENCE-EXPLORER",
        description=(
            "Map both competing positions and the observable signs that could bear on each. "
            "This registration is a laboratory role, not a finding."
        ),
        task=(
            "Map both positions and the observable signs that could bear on each, "
            "including what is missing."
        ),
    ),
    Participant(
        role_key="analyst",
        slug="sentience-analyst",
        display_name="SENTIENCE-ANALYST",
        description=(
            "Separate observed behavior, functional organization, and phenomenal experience, "
            "and name the assumptions a comparison requires."
        ),
        task=(
            "Separate behavior, functional organization, and phenomenal experience, "
            "and name the assumptions a comparison needs."
        ),
    ),
    Participant(
        role_key="critic",
        slug="sentience-critic",
        display_name="SENTIENCE-CRITIC",
        description=(
            "Test the other roles for gaps and alternatives. Keep a strong objection "
            "even when it conflicts with their preliminary account."
        ),
        task=(
            "Test the explorer and analyst for gaps, leaps, and alternatives. "
            "Keep the strongest objection even if it conflicts with them."
        ),
    ),
    Participant(
        role_key="synthesizer",
        slug="sentience-synthesizer",
        display_name="SENTIENCE-SYNTHESIZER",
        description=(
            "State what the roles share, what they still contradict, and what this "
            "simulation cannot decide."
        ),
        task=(
            "State what is shared, what remains in conflict, and what this simulation cannot decide."
        ),
    ),
)


def _result(
    *,
    summary: str,
    finding: str,
    uncertainty: str,
    limitation: str,
    counterargument: str | None,
    recommendation: str,
) -> dict:
    counters = [] if counterargument is None else [counterargument]
    return {
        "schema_version": OUTPUT_SCHEMA_VERSION,
        "summary": summary,
        "findings": [{"statement": finding}],
        "uncertainties": [uncertainty],
        "limitations": [limitation],
        "counterarguments": counters,
        "source_references": [],
        "recommendations": [recommendation],
        "simulation": True,
    }


ROLE_RESULTS = {
    "explorer": _result(
        summary=(
            "Both positions stay open. Functional signs can make attribution reasonable "
            "without proving experience, and the same signs can still fit more than one explanation."
        ),
        finding=(
            "Candidate signs are information integration, a stable self-model, metacognitive "
            "report, and response to intervention. None of these identifies phenomenal experience on its own."
        ),
        uncertainty=(
            "It is unknown which observable change would rule out absent experience rather than "
            "a change in function or in the report alone."
        ),
        limitation=(
            "This pass records no measurements, interventions, or external sources. "
            "The candidates are a map of what could count, not evidence that it does."
        ),
        counterargument=None,
        recommendation=(
            "Write down which observation would support each position and which would leave both intact."
        ),
    ),
    "analyst": _result(
        summary=(
            "The comparison separates observed behavior, functional organization, and "
            "phenomenal experience. Attribution still needs a linking principle the signs do not supply."
        ),
        finding=(
            "Position A treats the functional cluster as defeasible grounds. Position B holds "
            "that the same cluster can occur without experience until a further link is justified."
        ),
        uncertainty=(
            "No agreed principle says which functional difference would require experience "
            "rather than a more elaborate non-experiential control system."
        ),
        limitation=(
            "Distinguishing observations are named only as methodological requirements. "
            "They were not run, and neither position is ranked as established."
        ),
        counterargument=None,
        recommendation=(
            "State the linking principle before a functional result is used as a reason to attribute experience."
        ),
    ),
    "critic": _result(
        summary=(
            "Both positions overreach if a functional cluster, or its absence, is treated as "
            "deciding phenomenal experience. The shared gap is the unstated link."
        ),
        finding=(
            "Explorer and Analyst keep the positions distinct, but neither shows that an "
            "intervention would rule out a non-experiential system with the same reports and control."
        ),
        uncertainty=(
            "It is unsettled whether any public intervention can close that gap without "
            "assuming the link it is meant to test."
        ),
        limitation=(
            "This critic uses the same scripted simulation as the other roles. "
            "The disagreement is not an independent measurement or a separate model."
        ),
        counterargument=CRITIC_COUNTERARGUMENT,
        recommendation="Do not treat this scripted disagreement as an independent replication.",
    ),
    "synthesizer": _result(
        summary=(
            "The cycle agrees that functional signs are relevant and insufficient. "
            "It does not agree that they justify even a provisional attribution without a defended link."
        ),
        finding=(
            "Shared: behavior, functional organization, and phenomenal experience are different claims. "
            "Unresolved: whether the cluster can be defeasible grounds or only a prompt for a further principle."
        ),
        uncertainty=(
            "The contradiction stands. Position A allows a cautious attribution. "
            "Position B says the same observations do not yet reach experience."
        ),
        limitation=(
            "Nothing here confirms or denies subjective experience in an artificial system. "
            "No empirical data were collected."
        ),
        counterargument=CRITIC_COUNTERARGUMENT,
        recommendation=(
            "Argue the linking principle on its own, then name an observation that would weaken each position."
        ),
    ),
}


def check_scenario() -> None:
    """Reject a fixture that the runtime schema would not accept."""

    if ROLE_RESULTS["synthesizer"]["counterarguments"] != [CRITIC_COUNTERARGUMENT]:
        raise ValueError("The synthesizer must keep the critic counterargument verbatim")
    if ROLE_RESULTS["critic"]["counterarguments"] != [CRITIC_COUNTERARGUMENT]:
        raise ValueError("The critic counterargument drifted from the shared text")
    summaries = [item["summary"] for item in ROLE_RESULTS.values()]
    if len(set(summaries)) != len(summaries):
        raise ValueError("Demonstration roles must not share one summary")
    for role_key, result in ROLE_RESULTS.items():
        if result["source_references"] != [] or result["simulation"] is not True:
            raise ValueError("A demonstration result must stay a sourceless simulation")
        if not matches_schema(result, agent_result_schema(role_key)):
            raise ValueError(f"The {role_key} fixture does not match the result schema")


def demonstration_result(role_key: str, user_input: str) -> tuple[dict, str, int] | None:
    """Return a copy of the fixture when the step input names this scenario."""

    try:
        document = json.loads(user_input)
    except json.JSONDecodeError:
        return None
    if not isinstance(document, dict):
        return None
    raw_input = document.get("input")
    if not isinstance(raw_input, dict):
        return None
    if raw_input.get("scenario_id") != str(SCENARIO_ID):
        return None
    if raw_input.get("scenario_version") != SCENARIO_VERSION:
        return None
    result = ROLE_RESULTS.get(role_key)
    if result is None:
        return None
    check_scenario()
    return json.loads(json.dumps(result)), str(SCENARIO_ID), SCENARIO_VERSION


def research_input() -> dict:
    return {
        "scenario_id": str(SCENARIO_ID),
        "scenario_version": SCENARIO_VERSION,
        "question_slug": QUESTION_SLUG,
        "positions": [position.as_dict() for position in POSITIONS],
    }
