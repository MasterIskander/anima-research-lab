export const agentTypes = ["internal", "external"] as const;
export const agentOrigins = ["system", "laboratory"] as const;
export const agentStatuses = ["draft", "active", "disabled", "archived"] as const;
export const roleStatuses = ["draft", "active", "deprecated"] as const;
export const actorTypes = ["human", "agent", "system", "external"] as const;

export type AgentType = (typeof agentTypes)[number];
export type AgentOrigin = (typeof agentOrigins)[number];
export type AgentStatus = (typeof agentStatuses)[number];
export type RoleStatus = (typeof roleStatuses)[number];
export type ActorType = (typeof actorTypes)[number];

export type RoleSummary = {
  id: string;
  role_key: string;
  version: number;
  title: string;
  status: RoleStatus;
};

export type AgentSummary = {
  id: string;
  slug: string;
  display_name: string;
  agent_type: AgentType;
  status: AgentStatus;
};

export type RoleAssignment = {
  id: string;
  assigned_at: string;
  revoked_at: string | null;
  assigned_by_type: ActorType;
  assigned_by_id: string | null;
  role: RoleSummary;
};

export type AgentAssignment = {
  id: string;
  assigned_at: string;
  revoked_at: string | null;
  assigned_by_type: ActorType;
  assigned_by_id: string | null;
  agent: AgentSummary;
};

export type AgentProfileSummary = {
  id: string;
  display_name: string;
  provider_key: string;
  model_key: string;
  version: number;
  is_default: boolean;
};

export type ResearchAgent = {
  id: string;
  slug: string;
  display_name: string;
  description: string | null;
  agent_type: AgentType;
  origin: AgentOrigin;
  status: AgentStatus;
  created_at: string;
  updated_at: string;
  assignments: RoleAssignment[];
  default_model_profile: AgentProfileSummary | null;
};

export type ResearchRole = {
  id: string;
  role_key: string;
  version: number;
  title: string;
  description: string;
  responsibilities: string[];
  constraints: string[];
  status: RoleStatus;
  created_at: string;
  assignments: AgentAssignment[];
};

export type AgentListResult = { ok: true; items: ResearchAgent[] } | { ok: false };
export type RoleListResult = { ok: true; items: ResearchRole[] } | { ok: false };

export const emptyAgentsText = "No research agents registered yet.";

export const agentLoadErrorText = "The observatory could not load research agents.";

export const roleLoadErrorText = "The observatory could not load role definitions.";

export const roleDefinitionsNote =
  "These are role definitions, not agent instances. Responsibilities and constraints describe a research function. They are not executable instructions or permissions.";

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function readUuid(value: unknown): string | null {
  return typeof value === "string" && UUID_PATTERN.test(value) ? value : null;
}

function readTimestamp(value: unknown): string | null {
  return typeof value === "string" && value.length > 0 ? value : null;
}

function readOptionalTimestamp(value: unknown): string | null | undefined {
  if (value === null) {
    return null;
  }
  return readTimestamp(value) ?? undefined;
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

function readEnum<T extends string>(value: unknown, allowed: readonly T[]): T | null {
  return allowed.find((item) => item === value) ?? null;
}

function readStringList(value: unknown): string[] | null {
  if (!Array.isArray(value) || value.some((item) => typeof item !== "string" || item.length === 0)) {
    return null;
  }
  return value;
}

function readRoleSummary(value: unknown): RoleSummary | null {
  if (!isRecord(value)) {
    return null;
  }
  const id = readUuid(value.id);
  const roleKey = readText(value.role_key);
  const version = Number.isInteger(value.version) && Number(value.version) > 0 ? Number(value.version) : null;
  const title = readText(value.title);
  const status = readEnum(value.status, roleStatuses);
  if (!id || !roleKey || !version || !title || !status) {
    return null;
  }
  return { id, role_key: roleKey, version, title, status };
}

function readAgentSummary(value: unknown): AgentSummary | null {
  if (!isRecord(value)) {
    return null;
  }
  const id = readUuid(value.id);
  const slug = readText(value.slug);
  const displayName = readText(value.display_name);
  const agentType = readEnum(value.agent_type, agentTypes);
  const status = readEnum(value.status, agentStatuses);
  if (!id || !slug || !displayName || !agentType || !status) {
    return null;
  }
  return { id, slug, display_name: displayName, agent_type: agentType, status };
}

function readRoleAssignment(value: unknown): RoleAssignment | null {
  if (!isRecord(value)) {
    return null;
  }
  const id = readUuid(value.id);
  const assignedAt = readTimestamp(value.assigned_at);
  const revokedAt = readOptionalTimestamp(value.revoked_at);
  const assignedByType = readEnum(value.assigned_by_type, actorTypes);
  const assignedById = readOptionalText(value.assigned_by_id);
  const role = readRoleSummary(value.role);
  if (!id || !assignedAt || revokedAt === undefined || !assignedByType || assignedById === undefined || !role) {
    return null;
  }
  return {
    id,
    assigned_at: assignedAt,
    revoked_at: revokedAt,
    assigned_by_type: assignedByType,
    assigned_by_id: assignedById,
    role,
  };
}

function readAgentAssignment(value: unknown): AgentAssignment | null {
  if (!isRecord(value)) {
    return null;
  }
  const id = readUuid(value.id);
  const assignedAt = readTimestamp(value.assigned_at);
  const revokedAt = readOptionalTimestamp(value.revoked_at);
  const assignedByType = readEnum(value.assigned_by_type, actorTypes);
  const assignedById = readOptionalText(value.assigned_by_id);
  const agent = readAgentSummary(value.agent);
  if (!id || !assignedAt || revokedAt === undefined || !assignedByType || assignedById === undefined || !agent) {
    return null;
  }
  return {
    id,
    assigned_at: assignedAt,
    revoked_at: revokedAt,
    assigned_by_type: assignedByType,
    assigned_by_id: assignedById,
    agent,
  };
}

export function parseAgent(item: unknown): ResearchAgent | null {
  if (!isRecord(item) || !Array.isArray(item.assignments)) {
    return null;
  }
  const id = readUuid(item.id);
  const slug = readText(item.slug);
  const displayName = readText(item.display_name);
  const description = readOptionalText(item.description);
  const agentType = readEnum(item.agent_type, agentTypes);
  const origin = readEnum(item.origin, agentOrigins);
  const status = readEnum(item.status, agentStatuses);
  const createdAt = readTimestamp(item.created_at);
  const updatedAt = readTimestamp(item.updated_at);
  const defaultProfile = readProfileSummary(item.default_model_profile);
  if (
    !id ||
    !slug ||
    !displayName ||
    description === undefined ||
    !agentType ||
    !origin ||
    !status ||
    !createdAt ||
    !updatedAt ||
    defaultProfile === undefined
  ) {
    return null;
  }
  const assignments: RoleAssignment[] = [];
  for (const assignment of item.assignments) {
    const parsed = readRoleAssignment(assignment);
    if (!parsed) {
      return null;
    }
    assignments.push(parsed);
  }
  return {
    id,
    slug,
    display_name: displayName,
    description,
    agent_type: agentType,
    origin,
    status,
    created_at: createdAt,
    updated_at: updatedAt,
    assignments,
    default_model_profile: defaultProfile,
  };
}

function readProfileSummary(value: unknown): AgentProfileSummary | null | undefined {
  if (value === null) {
    return null;
  }
  if (!isRecord(value)) {
    return undefined;
  }
  const id = readUuid(value.id);
  const displayName = readText(value.display_name);
  const providerKey = readText(value.provider_key);
  const modelKey = readText(value.model_key);
  const version = Number.isInteger(value.version) && Number(value.version) > 0 ? Number(value.version) : null;
  if (!id || !displayName || !providerKey || !modelKey || !version || typeof value.is_default !== "boolean") {
    return undefined;
  }
  return {
    id,
    display_name: displayName,
    provider_key: providerKey,
    model_key: modelKey,
    version,
    is_default: value.is_default,
  };
}

export function parseAgentList(body: unknown): AgentListResult {
  if (!isRecord(body) || !Array.isArray(body.items)) {
    return { ok: false };
  }
  const items: ResearchAgent[] = [];
  for (const item of body.items) {
    const agent = parseAgent(item);
    if (!agent) {
      return { ok: false };
    }
    items.push(agent);
  }
  return { ok: true, items };
}

export function parseRole(item: unknown): ResearchRole | null {
  if (!isRecord(item) || !Array.isArray(item.assignments)) {
    return null;
  }
  const id = readUuid(item.id);
  const roleKey = readText(item.role_key);
  const version = Number.isInteger(item.version) && Number(item.version) > 0 ? Number(item.version) : null;
  const title = readText(item.title);
  const description = readText(item.description);
  const responsibilities = readStringList(item.responsibilities);
  const constraints = readStringList(item.constraints);
  const status = readEnum(item.status, roleStatuses);
  const createdAt = readTimestamp(item.created_at);
  if (
    !id ||
    !roleKey ||
    !version ||
    !title ||
    !description ||
    !responsibilities ||
    !constraints ||
    !status ||
    !createdAt
  ) {
    return null;
  }
  const assignments: AgentAssignment[] = [];
  for (const assignment of item.assignments) {
    const parsed = readAgentAssignment(assignment);
    if (!parsed) {
      return null;
    }
    assignments.push(parsed);
  }
  return {
    id,
    role_key: roleKey,
    version,
    title,
    description,
    responsibilities,
    constraints,
    status,
    created_at: createdAt,
    assignments,
  };
}

export function parseRoleList(body: unknown): RoleListResult {
  if (!isRecord(body) || !Array.isArray(body.items)) {
    return { ok: false };
  }
  const items: ResearchRole[] = [];
  for (const item of body.items) {
    const role = parseRole(item);
    if (!role) {
      return { ok: false };
    }
    items.push(role);
  }
  return { ok: true, items };
}

export function agentCountText(count: number): string {
  if (count === 0) {
    return emptyAgentsText;
  }
  if (count === 1) {
    return "1 research agent registered.";
  }
  return `${count} research agents registered.`;
}

export function agentStatusLabel(status: AgentStatus): string {
  if (status === "draft") return "Draft";
  if (status === "active") return "Active";
  if (status === "disabled") return "Disabled";
  return "Archived";
}

export function agentOriginLabel(origin: AgentOrigin): string {
  return origin === "system" ? "System agent" : "Laboratory agent";
}

export function activeRoleTitle(agent: ResearchAgent): string | null {
  const active = activeAssignments(agent.assignments);
  return active[0]?.role.title ?? null;
}

export function roleStatusLabel(status: RoleStatus): string {
  if (status === "draft") return "Draft";
  if (status === "active") return "Active";
  return "Deprecated";
}

export function activeAssignments(assignments: RoleAssignment[]): RoleAssignment[] {
  return assignments.filter((assignment) => assignment.revoked_at === null);
}
