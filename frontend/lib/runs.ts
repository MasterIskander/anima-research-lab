export type JsonValue =
  | null
  | string
  | number
  | boolean
  | JsonValue[]
  | { [key: string]: JsonValue };

export const runStatuses = [
  "created",
  "plan_proposed",
  "plan_approved",
  "running",
  "critique",
  "synthesis",
  "review_required",
  "completed",
  "failed",
  "cancelled",
  "budget_exhausted",
] as const;

export type RunStatus = (typeof runStatuses)[number];

export type RunQuestion = {
  id: string;
  slug: string;
  title: string;
};

export type ResearchRun = {
  id: string;
  question_id: string;
  title: string;
  objective: string;
  status: RunStatus;
  created_at: string;
  updated_at: string;
  started_at: string | null;
  completed_at: string | null;
  created_by_type: "human" | "agent" | "system" | "external";
  created_by_id: string | null;
  correlation_id: string | null;
  failure_reason: string | null;
  proposed_plan: { [key: string]: JsonValue } | null;
  approved_plan: { [key: string]: JsonValue } | null;
  result_summary: { [key: string]: JsonValue } | null;
  execution_metadata: { [key: string]: JsonValue } | null;
  question: RunQuestion;
};

export const RUN_PAGE_SIZE = 20;

export const emptyRunsText =
  "The workflow engine is available, but no research runs have been created.";

export const runLoadErrorText = "The observatory could not load research runs.";

export const runWorkflowNote =
  "Workflow status is the state of this run. It is not a judgement of the research question.";

const normalRunPath = [
  "created",
  "plan_proposed",
  "plan_approved",
  "running",
  "critique",
  "synthesis",
  "review_required",
  "completed",
] as const;

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export type LifecycleState = "complete" | "current" | "upcoming";

export type LifecycleStep = {
  status: RunStatus;
  label: string;
  state: LifecycleState;
};

export type LifecycleView = {
  steps: LifecycleStep[];
  terminal: RunStatus | null;
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function readUuid(value: unknown): string | null {
  if (typeof value !== "string" || !UUID_PATTERN.test(value)) {
    return null;
  }
  return value;
}

function readOptionalUuid(value: unknown): string | null | undefined {
  if (value === null) {
    return null;
  }
  return readUuid(value) ?? undefined;
}

function readTimestamp(value: unknown): string | null {
  if (typeof value !== "string" || Number.isNaN(Date.parse(value))) {
    return null;
  }
  return value;
}

function readOptionalTimestamp(value: unknown): string | null | undefined {
  if (value === null) {
    return null;
  }
  return readTimestamp(value) ?? undefined;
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

function readQuestion(value: unknown): RunQuestion | null {
  if (!isRecord(value)) {
    return null;
  }
  const id = readUuid(value.id);
  const slug = typeof value.slug === "string" && value.slug.length > 0 ? value.slug : null;
  const title = typeof value.title === "string" && value.title.length > 0 ? value.title : null;
  if (!id || !slug || !title) {
    return null;
  }
  return { id, slug, title };
}

export const completionIsNotTruth =
  "A completed run means the procedure finished. It does not establish that a hypothesis or claim is true.";

export function reviewDecisionLabel(value: string): string | null {
  switch (value) {
    case "approved":
      return "Approved";
    case "rejected":
      return "Rejected";
    case "inconclusive":
      return "Inconclusive";
    default:
      return null;
  }
}

export function runStatusLabel(status: RunStatus): string {
  switch (status) {
    case "created":
      return "Created";
    case "plan_proposed":
      return "Plan proposed";
    case "plan_approved":
      return "Plan approved";
    case "running":
      return "Running";
    case "critique":
      return "Critique";
    case "synthesis":
      return "Synthesis";
    case "review_required":
      return "Review required";
    case "completed":
      return "Completed";
    case "failed":
      return "Failed";
    case "cancelled":
      return "Cancelled";
    case "budget_exhausted":
      return "Budget exhausted";
  }
}

export function runStatusTone(status: RunStatus): "accent" | "caution" | "quiet" {
  if (status === "completed" || status === "running" || status === "critique" || status === "synthesis") {
    return "accent";
  }
  if (
    status === "plan_proposed" ||
    status === "plan_approved" ||
    status === "review_required" ||
    status === "failed" ||
    status === "cancelled" ||
    status === "budget_exhausted"
  ) {
    return "caution";
  }
  return "quiet";
}

export function lifecycleView(status: RunStatus): LifecycleView {
  const terminal =
    status === "failed" || status === "cancelled" || status === "budget_exhausted" ? status : null;
  const currentIndex = terminal
    ? -1
    : (normalRunPath as readonly RunStatus[]).indexOf(status);
  return {
    terminal,
    steps: normalRunPath.map((step, index) => ({
      status: step,
      label: runStatusLabel(step),
      state: terminal
        ? "upcoming"
        : index < currentIndex
          ? "complete"
          : index === currentIndex
            ? "current"
            : "upcoming",
    })),
  };
}

export function runCountText(count: number): string {
  if (count === 0) {
    return emptyRunsText;
  }
  if (count === 1) {
    return "1 research run recorded.";
  }
  return `${count} research runs recorded.`;
}

export function parseEventPage(value: string | undefined): number {
  if (!value || !/^[1-9][0-9]{0,4}$/.test(value)) {
    return 1;
  }
  return Number(value);
}

export type RunListResult =
  | { ok: true; items: ResearchRun[] }
  | { ok: false };

export function timelineLabel(eventType: string, occurred: string, actor: string): string {
  return `${eventType} · ${occurred} · ${actor}`;
}

export function parseRun(item: unknown): ResearchRun | null {
  if (!isRecord(item)) {
    return null;
  }
  const id = readUuid(item.id);
  const questionId = readUuid(item.question_id);
  const title = typeof item.title === "string" && item.title.trim().length > 0 ? item.title : null;
  const objective =
    typeof item.objective === "string" && item.objective.trim().length > 0 ? item.objective : null;
  const status = runStatuses.find((value) => value === item.status) ?? null;
  const createdAt = readTimestamp(item.created_at);
  const updatedAt = readTimestamp(item.updated_at);
  const startedAt = readOptionalTimestamp(item.started_at);
  const completedAt = readOptionalTimestamp(item.completed_at);
  const actorType =
    item.created_by_type === "human" ||
    item.created_by_type === "agent" ||
    item.created_by_type === "system" ||
    item.created_by_type === "external"
      ? item.created_by_type
      : null;
  const createdById =
    item.created_by_id === null
      ? null
      : typeof item.created_by_id === "string" && item.created_by_id.length > 0
        ? item.created_by_id
        : undefined;
  const correlationId = readOptionalUuid(item.correlation_id);
  const failureReason =
    item.failure_reason === null
      ? null
      : typeof item.failure_reason === "string"
        ? item.failure_reason
        : undefined;
  const proposedPlan = readJsonObject(item.proposed_plan);
  const approvedPlan = readJsonObject(item.approved_plan);
  const resultSummary = readJsonObject(item.result_summary);
  const executionMetadata = readJsonObject(item.execution_metadata);
  const question = readQuestion(item.question);
  if (
    !id ||
    !questionId ||
    !title ||
    !objective ||
    !status ||
    !createdAt ||
    !updatedAt ||
    startedAt === undefined ||
    completedAt === undefined ||
    !actorType ||
    createdById === undefined ||
    correlationId === undefined ||
    failureReason === undefined ||
    proposedPlan === undefined ||
    approvedPlan === undefined ||
    resultSummary === undefined ||
    executionMetadata === undefined ||
    !question ||
    question.id !== questionId
  ) {
    return null;
  }
  return {
    id,
    question_id: questionId,
    title,
    objective,
    status,
    created_at: createdAt,
    updated_at: updatedAt,
    started_at: startedAt,
    completed_at: completedAt,
    created_by_type: actorType,
    created_by_id: createdById,
    correlation_id: correlationId,
    failure_reason: failureReason,
    proposed_plan: proposedPlan,
    approved_plan: approvedPlan,
    result_summary: resultSummary,
    execution_metadata: executionMetadata,
    question,
  };
}

export function parseRunList(body: unknown): RunListResult {
  if (!isRecord(body) || !Array.isArray(body.items)) {
    return { ok: false };
  }
  const items: ResearchRun[] = [];
  for (const item of body.items) {
    const run = parseRun(item);
    if (!run) {
      return { ok: false };
    }
    items.push(run);
  }
  return { ok: true, items };
}
