export const programmeStatuses = [
  "preparing",
  "active",
  "paused",
  "completed",
  "archived",
] as const;

export const projectStatuses = [
  "draft",
  "active",
  "paused",
  "completed",
  "archived",
] as const;

export type ProgrammeStatus = (typeof programmeStatuses)[number];
export type ProjectStatus = (typeof projectStatuses)[number];

export type ResearchProgramme = {
  id: string;
  slug: string;
  title: string;
  description: string;
  status: ProgrammeStatus;
  created_at: string;
  updated_at: string;
};

export type ResearchProject = {
  id: string;
  programme_id: string;
  slug: string;
  title: string;
  description: string;
  status: ProjectStatus;
  created_at: string;
  updated_at: string;
};

export type RegistryResult<T> =
  | { ok: true; items: T[] }
  | { ok: false };

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const SLUG_PATTERN = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function readUuid(value: unknown): string | null {
  if (typeof value !== "string" || !UUID_PATTERN.test(value)) {
    return null;
  }
  return value;
}

function readSlug(value: unknown): string | null {
  if (typeof value !== "string" || value.length > 120 || !SLUG_PATTERN.test(value)) {
    return null;
  }
  return value;
}

function readText(value: unknown, maxLength: number): string | null {
  if (typeof value !== "string") {
    return null;
  }
  const trimmed = value.trim();
  if (trimmed.length === 0 || trimmed.length > maxLength) {
    return null;
  }
  return trimmed;
}

function readTimestamp(value: unknown): string | null {
  if (typeof value !== "string" || value.length < 10 || value.length > 64) {
    return null;
  }
  if (Number.isNaN(Date.parse(value))) {
    return null;
  }
  return value;
}

function readStatus<T extends string>(value: unknown, allowed: readonly T[]): T | null {
  if (typeof value !== "string") {
    return null;
  }
  return allowed.find((status) => status === value) ?? null;
}

export function parseProgrammeList(body: unknown): RegistryResult<ResearchProgramme> {
  if (!isRecord(body) || !Array.isArray(body.items)) {
    return { ok: false };
  }

  const items: ResearchProgramme[] = [];
  for (const item of body.items) {
    if (!isRecord(item)) {
      return { ok: false };
    }
    const id = readUuid(item.id);
    const slug = readSlug(item.slug);
    const title = readText(item.title, 200);
    const description = readText(item.description, 8000);
    const status = readStatus(item.status, programmeStatuses);
    const createdAt = readTimestamp(item.created_at);
    const updatedAt = readTimestamp(item.updated_at);
    if (!id || !slug || !title || !description || !status || !createdAt || !updatedAt) {
      return { ok: false };
    }
    items.push({
      id,
      slug,
      title,
      description,
      status,
      created_at: createdAt,
      updated_at: updatedAt,
    });
  }

  return { ok: true, items };
}

export function parseProjectList(body: unknown): RegistryResult<ResearchProject> {
  if (!isRecord(body) || !Array.isArray(body.items)) {
    return { ok: false };
  }

  const items: ResearchProject[] = [];
  for (const item of body.items) {
    if (!isRecord(item)) {
      return { ok: false };
    }
    const id = readUuid(item.id);
    const programmeId = readUuid(item.programme_id);
    const slug = readSlug(item.slug);
    const title = readText(item.title, 200);
    const description = readText(item.description, 8000);
    const status = readStatus(item.status, projectStatuses);
    const createdAt = readTimestamp(item.created_at);
    const updatedAt = readTimestamp(item.updated_at);
    if (
      !id ||
      !programmeId ||
      !slug ||
      !title ||
      !description ||
      !status ||
      !createdAt ||
      !updatedAt
    ) {
      return { ok: false };
    }
    items.push({
      id,
      programme_id: programmeId,
      slug,
      title,
      description,
      status,
      created_at: createdAt,
      updated_at: updatedAt,
    });
  }

  return { ok: true, items };
}

export function featuredProgramme(items: ResearchProgramme[]): ResearchProgramme | null {
  return items.find((item) => item.slug === "project-sentience") ?? items[0] ?? null;
}

export function statusLabel(status: ProgrammeStatus | ProjectStatus): string {
  switch (status) {
    case "preparing":
      return "Preparing";
    case "draft":
      return "Draft";
    case "active":
      return "Active";
    case "paused":
      return "Paused";
    case "completed":
      return "Completed";
    case "archived":
      return "Archived";
  }
}

export function statusTone(status: ProgrammeStatus | ProjectStatus): "caution" | "accent" | "quiet" {
  if (status === "preparing" || status === "paused") {
    return "caution";
  }
  if (status === "active" || status === "completed") {
    return "accent";
  }
  return "quiet";
}
