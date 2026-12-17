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

export const claimStatuses = [
  "proposed",
  "supported",
  "challenged",
  "mixed",
  "unresolved",
  "rejected",
] as const;

export const evidenceTypes = [
  "source_document",
  "research_paper",
  "dataset",
  "experiment",
  "observation",
  "model_output",
  "other",
] as const;

export const claimEvidenceRelations = ["supports", "challenges", "contextualizes"] as const;

export type ProgrammeStatus = (typeof programmeStatuses)[number];
export type ProjectStatus = (typeof projectStatuses)[number];
export type QuestionStatus = (typeof questionStatuses)[number];
export type QuestionPriority = (typeof questionPriorities)[number];
export type HypothesisStatus = (typeof hypothesisStatuses)[number];
export type ClaimStatus = (typeof claimStatuses)[number];
export type EvidenceType = (typeof evidenceTypes)[number];
export type ClaimEvidenceRelation = (typeof claimEvidenceRelations)[number];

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

export type EvidenceProvenance = {
  source_identity: string | null;
  source_url: string | null;
  source_reference: string | null;
  collection_method: string | null;
  collected_at: string | null;
  responsible_actor: string | null;
  version: string | null;
  checksum: string | null;
};

export type ResearchClaim = {
  id: string;
  question_id: string;
  hypothesis_id: string | null;
  slug: string;
  statement: string;
  explanation: string | null;
  status: ClaimStatus;
  created_at: string;
  updated_at: string;
  question: HypothesisQuestion;
  hypothesis: HypothesisQuestion | null;
};

export type ResearchEvidenceRecord = {
  id: string;
  slug: string;
  title: string;
  description: string;
  evidence_type: EvidenceType;
  source_url: string | null;
  source_reference: string | null;
  methodology: string | null;
  provenance: EvidenceProvenance;
  created_at: string;
  updated_at: string;
};

export type ClaimEvidenceLink = {
  id: string;
  relation: ClaimEvidenceRelation;
  rationale: string | null;
  created_at: string;
  evidence: ResearchEvidenceRecord;
};

export type EvidenceClaimLink = {
  id: string;
  relation: ClaimEvidenceRelation;
  rationale: string | null;
  created_at: string;
  claim: ResearchClaim;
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

function readSummary(value: unknown): HypothesisQuestion | null {
  if (!isRecord(value)) {
    return null;
  }
  const id = readUuid(value.id);
  const slug = readSlug(value.slug);
  const title = readText(value.title, 200);
  if (!id || !slug || !title) {
    return null;
  }
  return { id, slug, title };
}

function readProvenance(value: unknown): EvidenceProvenance | null {
  if (!isRecord(value)) {
    return null;
  }
  const textField = (key: string): string | null | undefined =>
    readOptionalText(value[key], 2000);
  const sourceIdentity = textField("source_identity");
  const sourceUrl = textField("source_url");
  const sourceReference = textField("source_reference");
  const collectionMethod = textField("collection_method");
  const responsibleActor = textField("responsible_actor");
  const version = textField("version");
  const checksum = textField("checksum");
  const collectedAt =
    value.collected_at === null || value.collected_at === undefined
      ? null
      : readTimestamp(value.collected_at);
  if (
    sourceIdentity === undefined ||
    sourceUrl === undefined ||
    sourceReference === undefined ||
    collectionMethod === undefined ||
    responsibleActor === undefined ||
    version === undefined ||
    checksum === undefined ||
    collectedAt === null && value.collected_at !== null && value.collected_at !== undefined
  ) {
    return null;
  }
  return {
    source_identity: sourceIdentity,
    source_url: sourceUrl,
    source_reference: sourceReference,
    collection_method: collectionMethod,
    collected_at: collectedAt,
    responsible_actor: responsibleActor,
    version,
    checksum,
  };
}

export function parseClaim(item: unknown): ResearchClaim | null {
  if (!isRecord(item)) {
    return null;
  }
  const id = readUuid(item.id);
  const questionId = readUuid(item.question_id);
  const hypothesisId =
    item.hypothesis_id === null || item.hypothesis_id === undefined
      ? null
      : readUuid(item.hypothesis_id);
  const slug = readSlug(item.slug);
  const statement = readText(item.statement, 8000);
  const explanation = readOptionalText(item.explanation, 8000);
  const status = readStatus(item.status, claimStatuses);
  const createdAt = readTimestamp(item.created_at);
  const updatedAt = readTimestamp(item.updated_at);
  const question = readSummary(item.question);
  const hypothesis =
    item.hypothesis === null || item.hypothesis === undefined
      ? null
      : readSummary(item.hypothesis);
  if (
    !id ||
    !questionId ||
    hypothesisId === undefined ||
    (hypothesisId !== null && !hypothesisId) ||
    !slug ||
    !statement ||
    explanation === undefined ||
    !status ||
    !createdAt ||
    !updatedAt ||
    !question ||
    question.id !== questionId ||
    (item.hypothesis !== null && item.hypothesis !== undefined && !hypothesis)
  ) {
    return null;
  }
  return {
    id,
    question_id: questionId,
    hypothesis_id: hypothesisId,
    slug,
    statement,
    explanation,
    status,
    created_at: createdAt,
    updated_at: updatedAt,
    question,
    hypothesis,
  };
}

export function parseClaimList(body: unknown): RegistryResult<ResearchClaim> {
  if (!isRecord(body) || !Array.isArray(body.items)) {
    return { ok: false };
  }
  const items: ResearchClaim[] = [];
  for (const item of body.items) {
    const claim = parseClaim(item);
    if (!claim) {
      return { ok: false };
    }
    items.push(claim);
  }
  return { ok: true, items };
}

export function parseEvidence(item: unknown): ResearchEvidenceRecord | null {
  if (!isRecord(item)) {
    return null;
  }
  const id = readUuid(item.id);
  const slug = readSlug(item.slug);
  const title = readText(item.title, 200);
  const description = readText(item.description, 8000);
  const evidenceType = readStatus(item.evidence_type, evidenceTypes);
  const sourceUrl = readOptionalText(item.source_url, 2000);
  const sourceReference = readOptionalText(item.source_reference, 2000);
  const methodology = readOptionalText(item.methodology, 8000);
  const provenance = readProvenance(item.provenance ?? {});
  const createdAt = readTimestamp(item.created_at);
  const updatedAt = readTimestamp(item.updated_at);
  if (
    !id ||
    !slug ||
    !title ||
    !description ||
    !evidenceType ||
    sourceUrl === undefined ||
    sourceReference === undefined ||
    methodology === undefined ||
    !provenance ||
    !createdAt ||
    !updatedAt
  ) {
    return null;
  }
  return {
    id,
    slug,
    title,
    description,
    evidence_type: evidenceType,
    source_url: sourceUrl,
    source_reference: sourceReference,
    methodology,
    provenance,
    created_at: createdAt,
    updated_at: updatedAt,
  };
}

export function parseEvidenceList(body: unknown): RegistryResult<ResearchEvidenceRecord> {
  if (!isRecord(body) || !Array.isArray(body.items)) {
    return { ok: false };
  }
  const items: ResearchEvidenceRecord[] = [];
  for (const item of body.items) {
    const record = parseEvidence(item);
    if (!record) {
      return { ok: false };
    }
    items.push(record);
  }
  return { ok: true, items };
}

export function parseClaimEvidenceList(body: unknown): RegistryResult<ClaimEvidenceLink> {
  if (!isRecord(body) || !Array.isArray(body.items)) {
    return { ok: false };
  }
  const items: ClaimEvidenceLink[] = [];
  for (const item of body.items) {
    if (!isRecord(item)) {
      return { ok: false };
    }
    const id = readUuid(item.id);
    const relation = readStatus(item.relation, claimEvidenceRelations);
    const rationale = readOptionalText(item.rationale, 8000);
    const createdAt = readTimestamp(item.created_at);
    const evidence = parseEvidence(item.evidence);
    if (!id || !relation || rationale === undefined || !createdAt || !evidence) {
      return { ok: false };
    }
    items.push({ id, relation, rationale, created_at: createdAt, evidence });
  }
  return { ok: true, items };
}

export function parseEvidenceClaimList(body: unknown): RegistryResult<EvidenceClaimLink> {
  if (!isRecord(body) || !Array.isArray(body.items)) {
    return { ok: false };
  }
  const items: EvidenceClaimLink[] = [];
  for (const item of body.items) {
    if (!isRecord(item)) {
      return { ok: false };
    }
    const id = readUuid(item.id);
    const relation = readStatus(item.relation, claimEvidenceRelations);
    const rationale = readOptionalText(item.rationale, 8000);
    const createdAt = readTimestamp(item.created_at);
    const claim = parseClaim(item.claim);
    if (!id || !relation || rationale === undefined || !createdAt || !claim) {
      return { ok: false };
    }
    items.push({ id, relation, rationale, created_at: createdAt, claim });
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
  status: ProgrammeStatus | ProjectStatus | QuestionStatus | HypothesisStatus | ClaimStatus,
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
    case "supported":
      return "Supported";
    case "challenged":
      return "Challenged";
    case "mixed":
      return "Mixed";
    case "unresolved":
      return "Unresolved";
    case "rejected":
      return "Rejected";
  }
}

export function statusTone(
  status: ProgrammeStatus | ProjectStatus | QuestionStatus | HypothesisStatus | ClaimStatus,
): "caution" | "accent" | "quiet" {
  if (
    status === "preparing" ||
    status === "paused" ||
    status === "open" ||
    status === "suspended" ||
    status === "proposed" ||
    status === "under_review" ||
    status === "challenged" ||
    status === "mixed"
  ) {
    return "caution";
  }
  if (
    status === "active" ||
    status === "completed" ||
    status === "investigating" ||
    status === "answered" ||
    status === "supported"
  ) {
    return "accent";
  }
  return "quiet";
}

export function relationLabel(relation: ClaimEvidenceRelation): string {
  switch (relation) {
    case "supports":
      return "Supports";
    case "challenges":
      return "Challenges";
    case "contextualizes":
      return "Contextualizes";
  }
}

export function evidenceTypeLabel(evidenceType: EvidenceType): string {
  switch (evidenceType) {
    case "source_document":
      return "Source document";
    case "research_paper":
      return "Research paper";
    case "dataset":
      return "Dataset";
    case "experiment":
      return "Experiment";
    case "observation":
      return "Observation";
    case "model_output":
      return "Model output";
    case "other":
      return "Other";
  }
}

export function claimCountText(count: number): string {
  if (count === 0) {
    return "No claims registered yet.";
  }
  if (count === 1) {
    return "1 claim registered.";
  }
  return `${count} claims registered.`;
}

export function evidenceCountText(count: number): string {
  if (count === 0) {
    return "No evidence registered yet.";
  }
  if (count === 1) {
    return "1 evidence record registered.";
  }
  return `${count} evidence records registered.`;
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
