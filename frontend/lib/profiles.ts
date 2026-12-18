export const profileStatuses = ["draft", "active", "deprecated", "archived"] as const;

export type ProfileStatus = (typeof profileStatuses)[number];

export type ProfileAgent = {
  id: string;
  slug: string;
  display_name: string;
  agent_type: "internal" | "external";
  status: "draft" | "active" | "disabled" | "archived";
};

export type JsonValue =
  | null
  | string
  | number
  | boolean
  | JsonValue[]
  | { [key: string]: JsonValue };

export type ModelProfile = {
  id: string;
  agent_id: string;
  profile_key: string;
  version: number;
  provider_key: string;
  model_key: string;
  display_name: string;
  description: string | null;
  configuration: { [key: string]: JsonValue };
  status: ProfileStatus;
  is_default: boolean;
  created_at: string;
  updated_at: string;
  agent: ProfileAgent;
};

export type ProfileListResult = { ok: true; items: ModelProfile[] } | { ok: false };

export const emptyProfilesText = "No model profiles registered yet.";

export const profileLoadErrorText = "The observatory could not load model profiles.";

export const profileMeaningNote =
  "A model profile is a technical configuration for an agent. It is not the agent, not a role, and it does not mean the agent is running research.";

export const sharedModelNote =
  "These profiles name the same provider and model. Sharing a model does not make their roles independent judges.";

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

const RESTRICTED_KEY_TOKENS = [
  "accesstoken",
  "apikey",
  "authorisation",
  "authorization",
  "chainofthought",
  "credential",
  "hiddenreasoning",
  "internalreasoning",
  "password",
  "privatekey",
  "privateprompt",
  "refreshtoken",
  "secret",
  "systemprompt",
] as const;

const ALLOWED_TOKEN_KEYS = new Set(["maxtokens", "maxnewtokens", "maxoutputtokens"]);

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function canonicalKey(key: string): string {
  return key.toLowerCase().replace(/[^a-z0-9]/g, "");
}

export function configurationKeyIsRestricted(key: string): boolean {
  const canonical = canonicalKey(key);
  if (!canonical) {
    return false;
  }
  if (RESTRICTED_KEY_TOKENS.some((token) => canonical.includes(token))) {
    return true;
  }
  return canonical.includes("token") && !ALLOWED_TOKEN_KEYS.has(canonical);
}

function readUuid(value: unknown): string | null {
  return typeof value === "string" && UUID_PATTERN.test(value) ? value : null;
}

function readText(value: unknown): string | null {
  return typeof value === "string" && value.trim().length > 0 ? value : null;
}

function readOptionalText(value: unknown): string | null | undefined {
  if (value === null) {
    return null;
  }
  return readText(value) ?? undefined;
}

function readTimestamp(value: unknown): string | null {
  return typeof value === "string" && value.length > 0 ? value : null;
}

function readJson(value: unknown, depth: number): JsonValue | undefined {
  if (depth > 8) {
    return undefined;
  }
  if (value === null || typeof value === "boolean") {
    return value;
  }
  if (typeof value === "string") {
    return value.length > 4000 ? undefined : value;
  }
  if (typeof value === "number") {
    return Number.isFinite(value) ? value : undefined;
  }
  if (Array.isArray(value)) {
    if (value.length > 100) {
      return undefined;
    }
    const items: JsonValue[] = [];
    for (const item of value) {
      const read = readJson(item, depth + 1);
      if (read === undefined) {
        return undefined;
      }
      items.push(read);
    }
    return items;
  }
  if (isRecord(value)) {
    const entries = Object.entries(value);
    if (entries.length > 50) {
      return undefined;
    }
    const record: { [key: string]: JsonValue } = {};
    for (const [key, item] of entries) {
      if (key.length > 120) {
        return undefined;
      }
      if (configurationKeyIsRestricted(key)) {
        record[key] = "[redacted]";
        continue;
      }
      const read = readJson(item, depth + 1);
      if (read === undefined) {
        return undefined;
      }
      record[key] = read;
    }
    return record;
  }
  return undefined;
}

export function parseModelProfile(item: unknown): ModelProfile | null {
  if (!isRecord(item) || !isRecord(item.agent)) {
    return null;
  }
  const id = readUuid(item.id);
  const agentId = readUuid(item.agent_id);
  const profileKey = readText(item.profile_key);
  const version = Number.isInteger(item.version) && Number(item.version) > 0 ? Number(item.version) : null;
  const providerKey = readText(item.provider_key);
  const modelKey = readText(item.model_key);
  const displayName = readText(item.display_name);
  const description = readOptionalText(item.description);
  const configuration = readJson(item.configuration, 0);
  const status = profileStatuses.find((value) => value === item.status) ?? null;
  const createdAt = readTimestamp(item.created_at);
  const updatedAt = readTimestamp(item.updated_at);
  const agent = readAgent(item.agent);
  if (
    !id ||
    !agentId ||
    !profileKey ||
    !version ||
    !providerKey ||
    !modelKey ||
    !displayName ||
    description === undefined ||
    !isRecord(configuration) ||
    !status ||
    typeof item.is_default !== "boolean" ||
    !createdAt ||
    !updatedAt ||
    !agent ||
    agent.id !== agentId
  ) {
    return null;
  }
  return {
    id,
    agent_id: agentId,
    profile_key: profileKey,
    version,
    provider_key: providerKey,
    model_key: modelKey,
    display_name: displayName,
    description,
    configuration,
    status,
    is_default: item.is_default,
    created_at: createdAt,
    updated_at: updatedAt,
    agent,
  };
}

function readAgent(value: Record<string, unknown>): ProfileAgent | null {
  const id = readUuid(value.id);
  const slug = readText(value.slug);
  const displayName = readText(value.display_name);
  const agentType = value.agent_type === "internal" || value.agent_type === "external" ? value.agent_type : null;
  const status =
    value.status === "draft" ||
    value.status === "active" ||
    value.status === "disabled" ||
    value.status === "archived"
      ? value.status
      : null;
  if (!id || !slug || !displayName || !agentType || !status) {
    return null;
  }
  return { id, slug, display_name: displayName, agent_type: agentType, status };
}

export function parseModelProfileList(body: unknown): ProfileListResult {
  if (!isRecord(body) || !Array.isArray(body.items)) {
    return { ok: false };
  }
  const items: ModelProfile[] = [];
  for (const item of body.items) {
    const profile = parseModelProfile(item);
    if (!profile) {
      return { ok: false };
    }
    items.push(profile);
  }
  return { ok: true, items };
}

export function profileCountText(count: number): string {
  if (count === 0) {
    return emptyProfilesText;
  }
  if (count === 1) {
    return "1 model profile registered.";
  }
  return `${count} model profiles registered.`;
}

export function profileStatusLabel(status: ProfileStatus): string {
  if (status === "draft") return "Draft";
  if (status === "active") return "Active";
  if (status === "deprecated") return "Deprecated";
  return "Archived";
}

export function profilesShareModel(items: ModelProfile[]): boolean {
  const seen = new Set<string>();
  for (const item of items) {
    const key = `${item.provider_key}:${item.model_key}`;
    if (seen.has(key)) {
      return true;
    }
    seen.add(key);
  }
  return false;
}

export function configurationText(configuration: { [key: string]: JsonValue }): string {
  if (Object.keys(configuration).length === 0) {
    return "No configuration parameters recorded.";
  }
  return JSON.stringify(configuration, null, 2);
}
