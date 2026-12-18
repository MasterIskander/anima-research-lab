export type JsonValue =
  | null
  | string
  | number
  | boolean
  | JsonValue[]
  | { [key: string]: JsonValue };

export type RunStep = {
  id: string;
  run_id: string;
  sequence: number;
  phase: string;
  role_key: string;
  agent_id: string;
  role_id: string;
  role_version: number;
  model_profile_id: string;
  model_profile_version: number;
  provider_key: string;
  model_key: string;
  status: "pending" | "running" | "succeeded" | "failed";
  input_payload: { [key: string]: JsonValue };
  output_payload: { [key: string]: JsonValue } | null;
  output_schema_version: number | null;
  execution_metadata: { [key: string]: JsonValue };
  error_code: string | null;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
  agent: { id: string; slug: string; display_name: string };
  role: { id: string; role_key: string; version: number; title: string };
};

export type StepListResult = { ok: true; items: RunStep[] } | { ok: false };

export const emptyStepsText = "No execution steps recorded yet.";

export const stepLoadErrorText = "The observatory could not load execution steps.";

export const simulationBanner =
  "This execution used MockProvider. It is a simulation and does not cite external scientific sources.";

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

const STATUSES = ["pending", "running", "succeeded", "failed"] as const;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function readUuid(value: unknown): string | null {
  return typeof value === "string" && UUID_PATTERN.test(value) ? value : null;
}

function readText(value: unknown): string | null {
  return typeof value === "string" && value.length > 0 ? value : null;
}

function readJsonObject(value: unknown): { [key: string]: JsonValue } | null | undefined {
  if (value === null) {
    return null;
  }
  if (!isRecord(value)) {
    return undefined;
  }
  return value as { [key: string]: JsonValue };
}

export function parseRunStep(item: unknown): RunStep | null {
  if (!isRecord(item) || !isRecord(item.agent) || !isRecord(item.role)) {
    return null;
  }
  const status = STATUSES.find((value) => value === item.status) ?? null;
  const input = readJsonObject(item.input_payload);
  const output = readJsonObject(item.output_payload);
  const metadata = readJsonObject(item.execution_metadata);
  const id = readUuid(item.id);
  const runId = readUuid(item.run_id);
  const agentId = readUuid(item.agent_id);
  const roleId = readUuid(item.role_id);
  const profileId = readUuid(item.model_profile_id);
  const agentName = readText(item.agent.display_name);
  const roleTitle = readText(item.role.title);
  if (
    !id ||
    !runId ||
    !agentId ||
    !roleId ||
    !profileId ||
    !status ||
    !input ||
    output === undefined ||
    !metadata ||
    !agentName ||
    !roleTitle ||
    typeof item.sequence !== "number" ||
    typeof item.role_version !== "number" ||
    typeof item.model_profile_version !== "number" ||
    typeof item.phase !== "string" ||
    typeof item.role_key !== "string" ||
    typeof item.provider_key !== "string" ||
    typeof item.model_key !== "string" ||
    typeof item.created_at !== "string"
  ) {
    return null;
  }
  return {
    id,
    run_id: runId,
    sequence: item.sequence,
    phase: item.phase,
    role_key: item.role_key,
    agent_id: agentId,
    role_id: roleId,
    role_version: item.role_version,
    model_profile_id: profileId,
    model_profile_version: item.model_profile_version,
    provider_key: item.provider_key,
    model_key: item.model_key,
    status,
    input_payload: input,
    output_payload: output,
    output_schema_version:
      typeof item.output_schema_version === "number" ? item.output_schema_version : null,
    execution_metadata: metadata,
    error_code: typeof item.error_code === "string" ? item.error_code : null,
    created_at: item.created_at,
    started_at: typeof item.started_at === "string" ? item.started_at : null,
    completed_at: typeof item.completed_at === "string" ? item.completed_at : null,
    agent: {
      id: agentId,
      slug: typeof item.agent.slug === "string" ? item.agent.slug : "",
      display_name: agentName,
    },
    role: {
      id: roleId,
      role_key: typeof item.role.role_key === "string" ? item.role.role_key : item.role_key,
      version: typeof item.role.version === "number" ? item.role.version : item.role_version,
      title: roleTitle,
    },
  };
}

export function parseRunStepList(body: unknown): StepListResult {
  if (!isRecord(body) || !Array.isArray(body.items)) {
    return { ok: false };
  }
  const items: RunStep[] = [];
  for (const item of body.items) {
    const step = parseRunStep(item);
    if (!step) {
      return { ok: false };
    }
    items.push(step);
  }
  return { ok: true, items };
}

export function executionIsSimulated(steps: RunStep[]): boolean {
  return steps.some((step) => step.execution_metadata.provider_type === "mock");
}

export function stringList(value: JsonValue | undefined): string[] {
  if (!Array.isArray(value)) {
    return [];
  }
  return value.filter((item): item is string => typeof item === "string");
}
