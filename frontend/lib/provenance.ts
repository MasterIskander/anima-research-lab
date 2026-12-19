export const provenanceKinds = [
  "SOURCE_DATA",
  "SCENARIO_ASSUMPTION",
  "AGENT_ARGUMENT",
  "INTERPRETATION",
  "CRITIQUE",
  "HUMAN_DECISION",
  "UNCLASSIFIED",
] as const;

export type ProvenanceKind = (typeof provenanceKinds)[number];

export type ProvenanceOrigin = {
  step_id: string;
  sequence: number;
  role_key: string;
  agent_id: string;
  agent_slug: string;
  agent_name: string;
  role_version: number;
  model_profile_id: string;
  model_profile_version: number;
  provider_key: string;
  model_key: string;
  scenario_version: number | null;
};

export type ProvenanceStatement = {
  id: string;
  kind: ProvenanceKind;
  text: string;
  origin: ProvenanceOrigin;
  input_position_keys: string[];
  supports_position_status: string;
  based_on_step_ids: string[];
  based_on_status: string;
  target_status: string;
};

export type ProvenanceReport = {
  run_id: string;
  status: string;
  question: { id: string; slug: string; title: string; status: string };
  sources: { status: string; items: unknown[] };
  scenario: {
    scenario_id: string;
    scenario_version: number;
    recorded_on: string;
    kind: string;
  } | null;
  positions: {
    id: string;
    kind: string;
    key: string;
    title: string;
    statement: string;
    limit: string;
    scenario_version: number | null;
  }[];
  arguments: ProvenanceStatement[];
  critique: ProvenanceStatement[];
  unclassified: ProvenanceStatement[];
  synthesis: {
    id: string;
    kind: string;
    text: string;
    origin: ProvenanceOrigin;
    based_on_step_ids: string[];
    based_on_status: string;
  } | null;
  conclusion: {
    kind: string;
    text: string;
    synthesis_status: string;
    synthesis_reason: string | null;
    source_status: string;
    counterarguments: { text: string; step_id: string | null }[];
  } | null;
  human_decision: {
    kind: string;
    decision: string;
    reviewer_id: string | null;
    reviewer_id_kind: string | null;
    identity_verified: false;
    event_id: string | null;
    status: string;
  } | null;
  gaps: string[];
  notice: string;
};

export const provenanceLoadErrorText = "The observatory could not load research provenance.";

export const provenanceKindLabel: Record<ProvenanceKind, string> = {
  SOURCE_DATA: "Source data",
  SCENARIO_ASSUMPTION: "Scenario assumption",
  AGENT_ARGUMENT: "Agent argument",
  INTERPRETATION: "Interpretation",
  CRITIQUE: "Critique",
  HUMAN_DECISION: "Human decision",
  UNCLASSIFIED: "Unclassified",
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function text(value: unknown): string | null {
  return typeof value === "string" && value.length > 0 ? value : null;
}

function kind(value: unknown): ProvenanceKind | null {
  return provenanceKinds.find((item) => item === value) ?? null;
}

function parseOrigin(value: unknown): ProvenanceOrigin | null {
  if (!isRecord(value)) {
    return null;
  }
  const stepId = text(value.step_id);
  const roleKey = text(value.role_key);
  const agentId = text(value.agent_id);
  const agentSlug = text(value.agent_slug);
  const agentName = text(value.agent_name);
  const profileId = text(value.model_profile_id);
  const provider = text(value.provider_key);
  const model = text(value.model_key);
  if (
    !stepId ||
    !roleKey ||
    !agentId ||
    !agentSlug ||
    !agentName ||
    !profileId ||
    !provider ||
    !model ||
    typeof value.sequence !== "number" ||
    typeof value.role_version !== "number" ||
    typeof value.model_profile_version !== "number" ||
    (value.scenario_version !== null && typeof value.scenario_version !== "number")
  ) {
    return null;
  }
  return {
    step_id: stepId,
    sequence: value.sequence,
    role_key: roleKey,
    agent_id: agentId,
    agent_slug: agentSlug,
    agent_name: agentName,
    role_version: value.role_version,
    model_profile_id: profileId,
    model_profile_version: value.model_profile_version,
    provider_key: provider,
    model_key: model,
    scenario_version: value.scenario_version,
  };
}

function stringList(value: unknown): string[] | null {
  if (!Array.isArray(value) || value.some((item) => typeof item !== "string")) {
    return null;
  }
  return value as string[];
}

function parseStatement(value: unknown): ProvenanceStatement | null {
  if (!isRecord(value)) {
    return null;
  }
  const id = text(value.id);
  const itemKind = kind(value.kind);
  const body = text(value.text);
  const origin = parseOrigin(value.origin);
  const positions = stringList(value.input_position_keys);
  const basedOn = stringList(value.based_on_step_ids);
  const support = text(value.supports_position_status);
  const basedStatus = text(value.based_on_status);
  const target = text(value.target_status);
  if (!id || !itemKind || !body || !origin || !positions || !basedOn || !support || !basedStatus || !target) {
    return null;
  }
  return {
    id,
    kind: itemKind,
    text: body,
    origin,
    input_position_keys: positions,
    supports_position_status: support,
    based_on_step_ids: basedOn,
    based_on_status: basedStatus,
    target_status: target,
  };
}

export function parseProvenance(body: unknown): ProvenanceReport | null {
  if (!isRecord(body) || !isRecord(body.question) || !isRecord(body.sources)) {
    return null;
  }
  if (
    !Array.isArray(body.positions) ||
    !Array.isArray(body.arguments) ||
    !Array.isArray(body.critique) ||
    !Array.isArray(body.unclassified)
  ) {
    return null;
  }
  if (!Array.isArray(body.gaps) || body.gaps.some((item) => typeof item !== "string")) {
    return null;
  }
  const runId = text(body.run_id);
  const status = text(body.status);
  const notice = text(body.notice);
  const questionId = text(body.question.id);
  const questionSlug = text(body.question.slug);
  const questionTitle = text(body.question.title);
  const questionStatus = text(body.question.status);
  const sourceStatus = text(body.sources.status);
  if (
    !runId ||
    !status ||
    !notice ||
    !questionId ||
    !questionSlug ||
    !questionTitle ||
    !questionStatus ||
    !sourceStatus ||
    !Array.isArray(body.sources.items)
  ) {
    return null;
  }
  const positions = [];
  for (const item of body.positions) {
    if (!isRecord(item)) {
      return null;
    }
    const id = text(item.id);
    const key = text(item.key);
    const title = text(item.title);
    const statement = text(item.statement);
    const limit = text(item.limit);
    const itemKind = text(item.kind);
    if (!id || !key || !title || !statement || !limit || itemKind !== "SCENARIO_ASSUMPTION") {
      return null;
    }
    positions.push({
      id,
      kind: itemKind,
      key,
      title,
      statement,
      limit,
      scenario_version: typeof item.scenario_version === "number" ? item.scenario_version : null,
    });
  }
  const argumentsList: ProvenanceStatement[] = [];
  for (const item of body.arguments) {
    const parsed = parseStatement(item);
    if (!parsed) {
      return null;
    }
    argumentsList.push(parsed);
  }
  const critique: ProvenanceStatement[] = [];
  for (const item of body.critique) {
    const parsed = parseStatement(item);
    if (!parsed) {
      return null;
    }
    critique.push(parsed);
  }
  const unclassified: ProvenanceStatement[] = [];
  for (const item of body.unclassified) {
    const parsed = parseStatement(item);
    if (!parsed) {
      return null;
    }
    unclassified.push(parsed);
  }
  let scenario: ProvenanceReport["scenario"] = null;
  if (body.scenario !== null) {
    if (!isRecord(body.scenario)) {
      return null;
    }
    const scenarioId = text(body.scenario.scenario_id);
    const recordedOn = text(body.scenario.recorded_on);
    const scenarioKind = text(body.scenario.kind);
    if (!scenarioId || !recordedOn || !scenarioKind || typeof body.scenario.scenario_version !== "number") {
      return null;
    }
    scenario = {
      scenario_id: scenarioId,
      scenario_version: body.scenario.scenario_version,
      recorded_on: recordedOn,
      kind: scenarioKind,
    };
  }
  let synthesis: ProvenanceReport["synthesis"] = null;
  if (body.synthesis !== null) {
    if (!isRecord(body.synthesis)) {
      return null;
    }
    const id = text(body.synthesis.id);
    const itemKind = text(body.synthesis.kind);
    const synthesisText = text(body.synthesis.text);
    const origin = parseOrigin(body.synthesis.origin);
    const basedOn = stringList(body.synthesis.based_on_step_ids);
    const basedStatus = text(body.synthesis.based_on_status);
    if (!id || !itemKind || !synthesisText || !origin || !basedOn || !basedStatus) {
      return null;
    }
    synthesis = {
      id,
      kind: itemKind,
      text: synthesisText,
      origin,
      based_on_step_ids: basedOn,
      based_on_status: basedStatus,
    };
  }
  let conclusion: ProvenanceReport["conclusion"] = null;
  if (body.conclusion !== null) {
    if (!isRecord(body.conclusion) || !Array.isArray(body.conclusion.counterarguments)) {
      return null;
    }
    const itemKind = text(body.conclusion.kind);
    const conclusionText = text(body.conclusion.text);
    const synthesisStatus = text(body.conclusion.synthesis_status);
    const sourceStatusValue = text(body.conclusion.source_status);
    const synthesisReason =
      body.conclusion.synthesis_reason === null ? null : text(body.conclusion.synthesis_reason);
    if (!itemKind || !conclusionText || !synthesisStatus || !sourceStatusValue || synthesisReason === undefined) {
      return null;
    }
    const counterarguments = [];
    for (const item of body.conclusion.counterarguments) {
      if (!isRecord(item) || typeof item.text !== "string") {
        return null;
      }
      counterarguments.push({
        text: item.text,
        step_id: typeof item.step_id === "string" ? item.step_id : null,
      });
    }
    conclusion = {
      kind: itemKind,
      text: conclusionText,
      synthesis_status: synthesisStatus,
      synthesis_reason: synthesisReason,
      source_status: sourceStatusValue,
      counterarguments,
    };
  }
  let human: ProvenanceReport["human_decision"] = null;
  if (body.human_decision !== null) {
    if (!isRecord(body.human_decision)) {
      return null;
    }
    const itemKind = text(body.human_decision.kind);
    const decision = text(body.human_decision.decision);
    const decisionStatus = text(body.human_decision.status);
    if (!itemKind || !decision || !decisionStatus) {
      return null;
    }
    if (body.human_decision.identity_verified !== false) {
      return null;
    }
    human = {
      kind: itemKind,
      decision,
      reviewer_id: typeof body.human_decision.reviewer_id === "string" ? body.human_decision.reviewer_id : null,
      reviewer_id_kind:
        typeof body.human_decision.reviewer_id_kind === "string" ? body.human_decision.reviewer_id_kind : null,
      identity_verified: false,
      event_id: typeof body.human_decision.event_id === "string" ? body.human_decision.event_id : null,
      status: decisionStatus,
    };
  }
  return {
    run_id: runId,
    status,
    question: {
      id: questionId,
      slug: questionSlug,
      title: questionTitle,
      status: questionStatus,
    },
    sources: { status: sourceStatus, items: body.sources.items },
    scenario,
    positions,
    arguments: argumentsList,
    critique,
    unclassified,
    synthesis,
    conclusion,
    human_decision: human,
    gaps: body.gaps as string[],
    notice,
  };
}

export function sourceStatusLabel(status: string): string {
  if (status === "no_external_sources") {
    return "No external sources";
  }
  if (status === "recorded") {
    return "Recorded source references";
  }
  if (status === "not_recorded") {
    return "Not recorded";
  }
  if (status === "invalid") {
    return "Invalid source references";
  }
  return "Not established";
}

export function linkStatusLabel(status: string): string {
  if (status === "recorded") {
    return "Recorded";
  }
  if (status === "not_established") {
    return "Not established";
  }
  return "Unknown";
}
