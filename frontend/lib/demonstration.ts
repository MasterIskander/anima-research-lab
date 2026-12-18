import type { JsonValue } from "@/lib/steps";

export type DemonstrationPosition = {
  key: string;
  title: string;
  statement: string;
  limit: string;
};

export type DemonstrationParticipant = {
  role_key: string;
  slug: string;
  display_name: string | null;
  description: string | null;
  status: string | null;
  agent_id: string | null;
  task: string | null;
  model_profile_id: string | null;
  model_profile_version: number | null;
  provider_key: string | null;
  model_key: string | null;
  planned_profile_id: string | null;
  planned_profile_version: number | null;
};

export type DemonstrationRun = {
  id: string;
  status: string;
  title: string;
  objective: string;
  correlation_id: string | null;
  failure_reason: string | null;
  review_decision: string | null;
  result_summary: { [key: string]: JsonValue } | null;
};

export type DemonstrationRecord = {
  scenario_id: string;
  scenario_version: number;
  programme_slug: string;
  programme_title: string;
  project_slug: string;
  project_title: string;
  question_id: string;
  question_slug: string;
  question_title: string;
  question_description: string;
  run: DemonstrationRun | null;
  positions: DemonstrationPosition[];
  participants: DemonstrationParticipant[];
  notices: string[];
};

export type DemonstrationPhase =
  | "not_prepared"
  | "incomplete"
  | "awaiting_approval"
  | "ready"
  | "executing"
  | "review_required"
  | "completed"
  | "failed";

export const demonstrationLoadErrorText =
  "The observatory could not load the PROJECT SENTIENCE demonstration.";

export const demonstrationPhaseCopy: Record<DemonstrationPhase, string> = {
  not_prepared: "Demonstration not prepared",
  incomplete: "Preparation incomplete",
  awaiting_approval: "Plan awaiting human approval",
  ready: "Plan approved, not yet executed",
  executing: "Execution in progress",
  review_required: "Human review required",
  completed: "Run completed",
  failed: "Run failed",
};

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function text(value: unknown): string | null {
  return typeof value === "string" && value.length > 0 ? value : null;
}

function uuid(value: unknown): string | null {
  return typeof value === "string" && UUID_PATTERN.test(value) ? value : null;
}

function optionalText(value: unknown): string | null | undefined {
  if (value === null) {
    return null;
  }
  return text(value);
}

function optionalUuid(value: unknown): string | null | undefined {
  if (value === null) {
    return null;
  }
  return uuid(value);
}

function optionalVersion(value: unknown): number | null | undefined {
  if (value === null) {
    return null;
  }
  return typeof value === "number" && Number.isInteger(value) && value > 0 ? value : undefined;
}

function parsePosition(value: unknown): DemonstrationPosition | null {
  if (!isRecord(value)) {
    return null;
  }
  const key = text(value.key);
  const title = text(value.title);
  const statement = text(value.statement);
  const limit = text(value.limit);
  if (!key || !title || !statement || !limit) {
    return null;
  }
  return { key, title, statement, limit };
}

function parseParticipant(value: unknown): DemonstrationParticipant | null {
  if (!isRecord(value)) {
    return null;
  }
  const roleKey = text(value.role_key);
  const slug = text(value.slug);
  const displayName = optionalText(value.display_name);
  const description = optionalText(value.description);
  const status = optionalText(value.status);
  const agentId = optionalUuid(value.agent_id);
  const task = optionalText(value.task);
  const profileId = optionalUuid(value.model_profile_id);
  const profileVersion = optionalVersion(value.model_profile_version);
  const providerKey = optionalText(value.provider_key);
  const modelKey = optionalText(value.model_key);
  const plannedProfileId = optionalUuid(value.planned_profile_id);
  const plannedProfileVersion = optionalVersion(value.planned_profile_version);
  if (
    !roleKey ||
    !slug ||
    displayName === undefined ||
    description === undefined ||
    status === undefined ||
    agentId === undefined ||
    task === undefined ||
    profileId === undefined ||
    profileVersion === undefined ||
    providerKey === undefined ||
    modelKey === undefined ||
    plannedProfileId === undefined ||
    plannedProfileVersion === undefined
  ) {
    return null;
  }
  return {
    role_key: roleKey,
    slug,
    display_name: displayName,
    description,
    status,
    agent_id: agentId,
    task,
    model_profile_id: profileId,
    model_profile_version: profileVersion,
    provider_key: providerKey,
    model_key: modelKey,
    planned_profile_id: plannedProfileId,
    planned_profile_version: plannedProfileVersion,
  };
}

function parseRun(value: unknown): DemonstrationRun | null | undefined {
  if (value === null) {
    return null;
  }
  if (!isRecord(value)) {
    return undefined;
  }
  const id = uuid(value.id);
  const status = text(value.status);
  const title = text(value.title);
  const objective = text(value.objective);
  const correlation = value.correlation_id === null ? null : uuid(value.correlation_id);
  const failure = optionalText(value.failure_reason);
  const review = optionalText(value.review_decision);
  const summary = value.result_summary;
  if (
    !id ||
    !status ||
    !title ||
    !objective ||
    correlation === undefined ||
    failure === undefined ||
    review === undefined ||
    (summary !== null && !isRecord(summary))
  ) {
    return undefined;
  }
  return {
    id,
    status,
    title,
    objective,
    correlation_id: correlation,
    failure_reason: failure,
    review_decision: review,
    result_summary: summary as { [key: string]: JsonValue } | null,
  };
}

export function parseDemonstration(body: unknown): DemonstrationRecord | null {
  if (!isRecord(body) || !Array.isArray(body.positions) || !Array.isArray(body.participants)) {
    return null;
  }
  if (!Array.isArray(body.notices) || body.notices.some((item) => typeof item !== "string")) {
    return null;
  }
  const scenarioId = uuid(body.scenario_id);
  const questionId = uuid(body.question_id);
  const programmeTitle = text(body.programme_title);
  const programmeSlug = text(body.programme_slug);
  const projectTitle = text(body.project_title);
  const projectSlug = text(body.project_slug);
  const questionSlug = text(body.question_slug);
  const questionTitle = text(body.question_title);
  const questionDescription = text(body.question_description);
  const version = body.scenario_version;
  const run = parseRun(body.run);
  if (
    !scenarioId ||
    !questionId ||
    !programmeTitle ||
    !programmeSlug ||
    !projectTitle ||
    !projectSlug ||
    !questionSlug ||
    !questionTitle ||
    !questionDescription ||
    typeof version !== "number" ||
    !Number.isInteger(version) ||
    version < 1 ||
    run === undefined
  ) {
    return null;
  }
  const positions: DemonstrationPosition[] = [];
  for (const item of body.positions) {
    const position = parsePosition(item);
    if (!position) {
      return null;
    }
    positions.push(position);
  }
  const participants: DemonstrationParticipant[] = [];
  for (const item of body.participants) {
    const participant = parseParticipant(item);
    if (!participant) {
      return null;
    }
    participants.push(participant);
  }
  return {
    scenario_id: scenarioId,
    scenario_version: version,
    programme_slug: programmeSlug,
    programme_title: programmeTitle,
    project_slug: projectSlug,
    project_title: projectTitle,
    question_id: questionId,
    question_slug: questionSlug,
    question_title: questionTitle,
    question_description: questionDescription,
    run,
    positions,
    participants,
    notices: body.notices as string[],
  };
}

export function demonstrationPhase(status: string | null): DemonstrationPhase {
  if (status === null) {
    return "not_prepared";
  }
  if (status === "created") {
    return "incomplete";
  }
  if (status === "plan_proposed") {
    return "awaiting_approval";
  }
  if (status === "plan_approved") {
    return "ready";
  }
  if (status === "running" || status === "critique" || status === "synthesis") {
    return "executing";
  }
  if (status === "review_required") {
    return "review_required";
  }
  if (status === "completed") {
    return "completed";
  }
  return "failed";
}
