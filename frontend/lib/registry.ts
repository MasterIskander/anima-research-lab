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

export const questionStatuses = [
  "open",
  "investigating",
  "answered",
  "suspended",
  "archived",
] as const;

export const questionPriorities = ["low", "normal", "high"] as const;

export const hypothesisStatuses = ["draft", "proposed", "under_review", "archived"] as const;

export type ProgrammeStatus = (typeof programmeStatuses)[number];
export type ProjectStatus = (typeof projectStatuses)[number];
export type QuestionStatus = (typeof questionStatuses)[number];
export type QuestionPriority = (typeof questionPriorities)[number];
export type HypothesisStatus = (typeof hypothesisStatuses)[number];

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

export type ResearchQuestion = {
  id: string;
  project_id: string;
  slug: string;
  title: string;
  description: string;
  status: QuestionStatus;
  priority: QuestionPriority;
  created_at: string;
  updated_at: string;
};

export type RegistryResult<T> =
  | { ok: true; items: T[] }
  | { ok: false };

export type HypothesisQuestion = {
  id: string;
  slug: string;
  title: string;
};

export type ResearchHypothesis = {
  id: string;
  question_id: string;
  slug: string;
  title: string;
  statement: string;
  rationale: string | null;
  scope: string | null;
  status: HypothesisStatus;
  created_at: string;
  updated_at: string;
  question: HypothesisQuestion;
};

export type RecordResult<T> =
  | { ok: true; record: T }
  | { ok: false; status: number | null };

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

export function parseQuestion(item: unknown): ResearchQuestion | null {
  if (!isRecord(item)) {
    return null;
  }
  const id = readUuid(item.id);
  const projectId = readUuid(item.project_id);
  const slug = readSlug(item.slug);
  const title = readText(item.title, 200);
  const description = readText(item.description, 8000);
  const status = readStatus(item.status, questionStatuses);
  const priority = readStatus(item.priority, questionPriorities);
  const createdAt = readTimestamp(item.created_at);
  const updatedAt = readTimestamp(item.updated_at);
  if (
    !id ||
    !projectId ||
    !slug ||
    !title ||
    !description ||
    !status ||
    !priority ||
    !createdAt ||
    !updatedAt
  ) {
    return null;
  }
  return {
    id,
    project_id: projectId,
    slug,
    title,
    description,
    status,
    priority,
    created_at: createdAt,
    updated_at: updatedAt,
  };
}

export function parseQuestionList(body: unknown): RegistryResult<ResearchQuestion> {
  if (!isRecord(body) || !Array.isArray(body.items)) {
    return { ok: false };
  }
  const items: ResearchQuestion[] = [];
  for (const item of body.items) {
    const question = parseQuestion(item);
    if (!question) {
      return { ok: false };
    }
    items.push(question);
  }
  return { ok: true, items };
}

export function parseProject(item: unknown): ResearchProject | null {
  const parsed = parseProjectList({ items: [item] });
  if (!parsed.ok || parsed.items.length !== 1) {
    return null;
  }
  return parsed.items[0] ?? null;
}

function readOptionalText(value: unknown, maxLength: number): string | null | undefined {
  if (value === null || value === undefined) {
    return null;
  }
  if (typeof value !== "string") {
    return undefined;
  }
  const trimmed = value.trim();
  if (trimmed.length === 0) {
    return null;
  }
  if (trimmed.length > maxLength) {
    return undefined;
  }
  return trimmed;
}

export function parseHypothesis(item: unknown): ResearchHypothesis | null {
  if (!isRecord(item) || !isRecord(item.question)) {
    return null;
  }
  const id = readUuid(item.id);
  const questionId = readUuid(item.question_id);
  const slug = readSlug(item.slug);
  const title = readText(item.title, 200);
  const statement = readText(item.statement, 8000);
  const rationale = readOptionalText(item.rationale, 8000);
  const scope = readOptionalText(item.scope, 8000);
  const status = readStatus(item.status, hypothesisStatuses);
  const createdAt = readTimestamp(item.created_at);
  const updatedAt = readTimestamp(item.updated_at);
  const relatedId = readUuid(item.question.id);
  const relatedSlug = readSlug(item.question.slug);
  const relatedTitle = readText(item.question.title, 200);
  if (
    !id ||
    !questionId ||
    !slug ||
    !title ||
    !statement ||
    rationale === undefined ||
    scope === undefined ||
    !status ||
    !createdAt ||
    !updatedAt ||
    !relatedId ||
    !relatedSlug ||
    !relatedTitle ||
    relatedId !== questionId
  ) {
    return null;
  }
  return {
    id,
    question_id: questionId,
    slug,
    title,
    statement,
    rationale,
    scope,
    status,
    created_at: createdAt,
    updated_at: updatedAt,
    question: { id: relatedId, slug: relatedSlug, title: relatedTitle },
  };
}

export function parseHypothesisList(body: unknown): RegistryResult<ResearchHypothesis> {
  if (!isRecord(body) || !Array.isArray(body.items)) {
    return { ok: false };
  }
  const items: ResearchHypothesis[] = [];
  for (const item of body.items) {
    const hypothesis = parseHypothesis(item);
    if (!hypothesis) {
      return { ok: false };
    }
    items.push(hypothesis);
  }
  return { ok: true, items };
}

export function questionCountText(count: number): string {
  if (count === 0) {
    return "No research questions recorded yet.";
  }
  if (count === 1) {
    return "1 research question recorded.";
  }
  return `${count} research questions recorded.`;
}

export function hypothesisCountText(count: number): string {
  if (count === 0) {
    return "No hypotheses registered yet.";
  }
  if (count === 1) {
    return "1 hypothesis registered.";
  }
  return `${count} hypotheses registered.`;
}

export function isRegistryId(value: string): boolean {
  return UUID_PATTERN.test(value);
}

export function featuredProgramme(items: ResearchProgramme[]): ResearchProgramme | null {
  return items.find((item) => item.slug === "project-sentience") ?? items[0] ?? null;
}

export function statusLabel(
  status: ProgrammeStatus | ProjectStatus | QuestionStatus | HypothesisStatus,
): string {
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
    case "open":
      return "Open";
    case "investigating":
      return "Investigating";
    case "answered":
      return "Answered";
    case "suspended":
      return "Suspended";
    case "proposed":
      return "Proposed";
    case "under_review":
      return "Under review";
  }
}

export function statusTone(
  status: ProgrammeStatus | ProjectStatus | QuestionStatus | HypothesisStatus,
): "caution" | "accent" | "quiet" {
  if (
    status === "preparing" ||
    status === "paused" ||
    status === "open" ||
    status === "suspended" ||
    status === "proposed" ||
    status === "under_review"
  ) {
    return "caution";
  }
  if (
    status === "active" ||
    status === "completed" ||
    status === "investigating" ||
    status === "answered"
  ) {
    return "accent";
  }
  return "quiet";
}

export function priorityLabel(priority: QuestionPriority): string {
  switch (priority) {
    case "low":
      return "Low";
    case "normal":
      return "Normal";
    case "high":
      return "High";
  }
}
