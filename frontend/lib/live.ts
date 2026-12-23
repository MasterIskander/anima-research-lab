const actorTypes = ["human", "agent", "system", "external"] as const;
const runStatuses = [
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

type ActorType = (typeof actorTypes)[number];
type RunStatus = (typeof runStatuses)[number];

export const connectionStates = ["Connecting", "Live", "Reconnecting", "Disconnected"] as const;

export type ConnectionState = (typeof connectionStates)[number];

export type StreamEvent = {
  id: string;
  event_type: string;
  occurred_at: string;
  recorded_at: string;
  actor_type: ActorType;
  actor_id?: string;
  step_id?: string;
  sequence?: number;
  phase?: string;
  provider_key?: string;
  model_key?: string;
  profile_version?: number;
  step_count?: number;
  reason?: string;
  from_status?: RunStatus;
  to_status?: RunStatus;
  review_decision?: "approved" | "rejected" | "inconclusive";
  reviewer_id?: string;
};

export type LiveRunState = {
  status: string;
  events: StreamEvent[];
  connection: ConnectionState;
};

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const EVENT_TYPE_PATTERN = /^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*){2,}$/;
const SAFE_ID_PATTERN = /^[A-Za-z0-9][A-Za-z0-9._:+/-]{0,199}$/;
const PHASE_PATTERN = /^[a-z][a-z0-9_]{0,39}$/;
const PROVIDER_PATTERN = /^[a-z][a-z0-9_-]{0,79}$/;
const MODEL_PATTERN = /^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$/;
const REASON_PATTERN = /^[a-z][a-z0-9_]{0,79}$/;
const TERMINAL = new Set(["completed", "failed", "cancelled", "budget_exhausted"]);
const ALLOWED_KEYS = new Set([
  "id",
  "event_type",
  "occurred_at",
  "recorded_at",
  "actor_type",
  "actor_id",
  "step_id",
  "sequence",
  "phase",
  "provider_key",
  "model_key",
  "profile_version",
  "step_count",
  "reason",
  "from_status",
  "to_status",
  "review_decision",
  "reviewer_id",
]);

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function readUuid(value: unknown): string | null {
  return typeof value === "string" && UUID_PATTERN.test(value) ? value : null;
}

function readTimestamp(value: unknown): string | null {
  if (typeof value !== "string" || Number.isNaN(Date.parse(value))) {
    return null;
  }
  return value;
}

function optionalMatch(value: unknown, pattern: RegExp): string | undefined | null {
  if (value === undefined) {
    return undefined;
  }
  if (typeof value !== "string" || !pattern.test(value) || value.includes("@")) {
    return null;
  }
  return value;
}

function optionalPositiveInt(value: unknown): number | undefined | null {
  if (value === undefined) {
    return undefined;
  }
  if (typeof value !== "number" || !Number.isInteger(value) || value < 1) {
    return null;
  }
  return value;
}

export function isTerminalStatus(status: string): boolean {
  return TERMINAL.has(status);
}

export function parseStreamEvent(value: unknown): StreamEvent | null {
  if (!isRecord(value)) {
    return null;
  }
  if (Object.keys(value).some((key) => !ALLOWED_KEYS.has(key))) {
    return null;
  }
  const id = readUuid(value.id);
  const eventType =
    typeof value.event_type === "string" &&
    value.event_type.length <= 120 &&
    EVENT_TYPE_PATTERN.test(value.event_type)
      ? value.event_type
      : null;
  const occurredAt = readTimestamp(value.occurred_at);
  const recordedAt = readTimestamp(value.recorded_at);
  const actorType = actorTypes.find((actor) => actor === value.actor_type) ?? null;
  const actorId = optionalMatch(value.actor_id, SAFE_ID_PATTERN);
  const stepId = value.step_id === undefined ? undefined : readUuid(value.step_id);
  const sequence = optionalPositiveInt(value.sequence);
  const phase = optionalMatch(value.phase, PHASE_PATTERN);
  const providerKey = optionalMatch(value.provider_key, PROVIDER_PATTERN);
  const modelKey = optionalMatch(value.model_key, MODEL_PATTERN);
  const profileVersion = optionalPositiveInt(value.profile_version);
  const stepCount =
    value.step_count === undefined
      ? undefined
      : typeof value.step_count === "number" &&
          Number.isInteger(value.step_count) &&
          value.step_count >= 0
        ? value.step_count
        : null;
  const reason = optionalMatch(value.reason, REASON_PATTERN);
  const fromStatus =
    value.from_status === undefined
      ? undefined
      : (runStatuses.find((status) => status === value.from_status) ?? null);
  const toStatus =
    value.to_status === undefined
      ? undefined
      : (runStatuses.find((status) => status === value.to_status) ?? null);
  const reviewDecision =
    value.review_decision === undefined
      ? undefined
      : value.review_decision === "approved" ||
          value.review_decision === "rejected" ||
          value.review_decision === "inconclusive"
        ? value.review_decision
        : null;
  const reviewerId = optionalMatch(value.reviewer_id, SAFE_ID_PATTERN);
  if (
    !id ||
    !eventType ||
    !occurredAt ||
    !recordedAt ||
    !actorType ||
    actorId === null ||
    stepId === null ||
    sequence === null ||
    phase === null ||
    providerKey === null ||
    modelKey === null ||
    profileVersion === null ||
    stepCount === null ||
    reason === null ||
    fromStatus === null ||
    toStatus === null ||
    reviewDecision === null ||
    reviewerId === null
  ) {
    return null;
  }
  const event: StreamEvent = {
    id,
    event_type: eventType,
    occurred_at: occurredAt,
    recorded_at: recordedAt,
    actor_type: actorType,
  };
  if (actorId) event.actor_id = actorId;
  if (stepId) event.step_id = stepId;
  if (sequence) event.sequence = sequence;
  if (phase) event.phase = phase;
  if (providerKey) event.provider_key = providerKey;
  if (modelKey) event.model_key = modelKey;
  if (profileVersion) event.profile_version = profileVersion;
  if (stepCount !== undefined) event.step_count = stepCount;
  if (reason) event.reason = reason;
  if (fromStatus) event.from_status = fromStatus;
  if (toStatus) event.to_status = toStatus;
  if (reviewDecision) event.review_decision = reviewDecision;
  if (reviewerId) event.reviewer_id = reviewerId;
  return event;
}

export function appendStreamEvent(events: StreamEvent[], incoming: StreamEvent): StreamEvent[] {
  const index = events.findIndex((event) => event.id === incoming.id);
  const next =
    index === -1
      ? [...events, incoming]
      : events.map((event, current) => (current === index ? { ...event, ...incoming } : event));
  return next.sort((left, right) => {
    const byTime = left.recorded_at.localeCompare(right.recorded_at);
    return byTime !== 0 ? byTime : left.id.localeCompare(right.id);
  });
}

export function researchStatusFromEvents(initial: string, events: StreamEvent[]): string {
  let status = initial;
  for (const event of events) {
    if (event.to_status) {
      status = event.to_status;
    }
  }
  return status;
}

export function stepProgressLabel(events: StreamEvent[], stepId: string): string | null {
  let label: string | null = null;
  for (const event of events) {
    if (event.step_id !== stepId) {
      continue;
    }
    if (event.event_type === "research.run.step_created") label = "created";
    if (event.event_type === "research.run.step_started") label = "started";
    if (event.event_type === "research.run.step_completed") label = "completed";
    if (event.event_type === "research.run.step_failed") label = "failed";
  }
  return label;
}

export function shouldRefreshRecords(event: StreamEvent): boolean {
  return (
    event.event_type === "research.run.step_created" ||
    event.event_type === "research.run.step_completed" ||
    event.event_type === "research.run.step_failed" ||
    event.event_type === "research.run.execution_completed" ||
    event.event_type === "research.run.execution_failed" ||
    event.event_type === "research.run.completed" ||
    event.to_status !== undefined
  );
}

export function connectionAfterOpen(): ConnectionState {
  return "Live";
}

export function connectionAfterError(researchStatus: string): ConnectionState {
  return isTerminalStatus(researchStatus) ? "Disconnected" : "Reconnecting";
}

export function connectionAfterClose(researchStatus: string): ConnectionState {
  return isTerminalStatus(researchStatus) ? "Disconnected" : "Reconnecting";
}

export function researchStatusAfterDisconnect(current: string): string {
  return current;
}

type EventSourceLike = {
  addEventListener: (type: string, listener: (event: MessageEvent<string>) => void) => void;
  close: () => void;
  onopen: ((event: Event) => void) | null;
  onerror: ((event: Event) => void) | null;
  readyState: number;
};

export function openRunStream(options: {
  runId: string;
  onEvent: (event: StreamEvent) => void;
  onConnection: (state: ConnectionState) => void;
  onLive?: () => void;
  researchStatus: () => string;
  EventSourceImpl?: new (url: string) => EventSourceLike;
}): () => void {
  const Source = options.EventSourceImpl ?? EventSource;
  options.onConnection("Connecting");
  const source = new Source(`/api/v1/runs/${options.runId}/stream`);
  source.onopen = () => {
    options.onConnection(connectionAfterOpen());
    options.onLive?.();
  };
  source.addEventListener("research_event", (message) => {
    let parsed: unknown;
    try {
      parsed = JSON.parse(message.data) as unknown;
    } catch {
      return;
    }
    const event = parseStreamEvent(parsed);
    if (!event) {
      return;
    }
    options.onEvent(event);
  });
  source.onerror = () => {
    const status = options.researchStatus();
    if (isTerminalStatus(status)) {
      source.close();
      options.onConnection("Disconnected");
      return;
    }
    options.onConnection(connectionAfterError(status));
  };
  return () => {
    source.close();
    options.onConnection("Disconnected");
  };
}

export function createRefreshGate() {
  let current = 0;
  return {
    next() {
      current += 1;
      return current;
    },
    isCurrent(token: number) {
      return token === current;
    },
  };
}

export type RefreshGate = ReturnType<typeof createRefreshGate>;

export type JsonHttpResponse = {
  ok: boolean;
  json: () => Promise<unknown>;
};

export type LiveRecordWriters<TStep, TSummary> = {
  setStatus: (value: string) => void;
  setReviewDecision: (value: string | null) => void;
  setFailureReason: (value: string | null) => void;
  setResultSummary: (value: TSummary) => void;
  setSteps: (value: TStep[]) => void;
  setEvents: (update: (current: StreamEvent[]) => StreamEvent[]) => void;
};

export type RestRunRecord<TSummary> = {
  id: string;
  status: string;
  review_decision: string | null;
  failure_reason: string | null;
  result_summary: TSummary;
};

export type RestEventRecord = {
  id: string;
  event_type: string;
  occurred_at: string;
  recorded_at: string;
  actor_type: ActorType;
  actor_id: string | null;
};

export function restEventToStreamEvent(event: RestEventRecord): StreamEvent {
  const projected: StreamEvent = {
    id: event.id,
    event_type: event.event_type,
    occurred_at: event.occurred_at,
    recorded_at: event.recorded_at,
    actor_type: event.actor_type,
  };
  if (event.actor_id) {
    projected.actor_id = event.actor_id;
  }
  return projected;
}

export async function refreshLiveRecords<TStep, TSummary, TEvent extends RestEventRecord>(options: {
  runId: string;
  gate: RefreshGate;
  writers: LiveRecordWriters<TStep, TSummary>;
  fetchDemonstration: () => Promise<JsonHttpResponse>;
  fetchSteps: () => Promise<JsonHttpResponse>;
  fetchEvents: () => Promise<JsonHttpResponse>;
  parseDemonstration: (body: unknown) => { run: RestRunRecord<TSummary> | null } | null;
  parseSteps: (body: unknown) => { ok: true; items: TStep[] } | { ok: false };
  parseEvents: (body: unknown) => { ok: true; items: TEvent[] } | { ok: false };
}): Promise<void> {
  const token = options.gate.next();
  const [demonstration, steps, events] = await Promise.all([
    options.fetchDemonstration(),
    options.fetchSteps(),
    options.fetchEvents(),
  ]);
  if (!options.gate.isCurrent(token)) {
    return;
  }

  let runRecord: RestRunRecord<TSummary> | null = null;
  if (demonstration.ok) {
    const body = await demonstration.json();
    if (!options.gate.isCurrent(token)) {
      return;
    }
    const record = options.parseDemonstration(body);
    if (!options.gate.isCurrent(token)) {
      return;
    }
    if (record?.run && record.run.id === options.runId) {
      runRecord = record.run;
    }
  }

  if (!options.gate.isCurrent(token)) {
    return;
  }
  let nextSteps: TStep[] | null = null;
  if (steps.ok) {
    const body = await steps.json();
    if (!options.gate.isCurrent(token)) {
      return;
    }
    const parsed = options.parseSteps(body);
    if (!options.gate.isCurrent(token)) {
      return;
    }
    if (parsed.ok) {
      nextSteps = parsed.items;
    }
  }

  if (!options.gate.isCurrent(token)) {
    return;
  }
  let nextEvents: TEvent[] | null = null;
  if (events.ok) {
    const body = await events.json();
    if (!options.gate.isCurrent(token)) {
      return;
    }
    const parsed = options.parseEvents(body);
    if (!options.gate.isCurrent(token)) {
      return;
    }
    if (parsed.ok) {
      nextEvents = parsed.items;
    }
  }

  if (!options.gate.isCurrent(token)) {
    return;
  }
  if (runRecord) {
    options.writers.setStatus(runRecord.status);
    options.writers.setReviewDecision(runRecord.review_decision);
    options.writers.setFailureReason(runRecord.failure_reason);
    options.writers.setResultSummary(runRecord.result_summary);
  }
  if (nextSteps) {
    options.writers.setSteps(nextSteps);
  }
  if (nextEvents) {
    const eventsToApply = nextEvents;
    options.writers.setEvents((current) =>
      eventsToApply.reduce(
        (next, item) => appendStreamEvent(next, restEventToStreamEvent(item)),
        current,
      ),
    );
  }
}
