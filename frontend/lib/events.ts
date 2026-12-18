export const actorTypes = ["human", "agent", "system", "external"] as const;

export type ActorType = (typeof actorTypes)[number];

export type JsonValue =
  | null
  | string
  | number
  | boolean
  | JsonValue[]
  | { [key: string]: JsonValue };

export type ResearchEvent = {
  id: string;
  event_type: string;
  schema_version: number;
  occurred_at: string;
  recorded_at: string;
  actor_type: ActorType;
  actor_id: string | null;
  subject_type: string;
  subject_id: string | null;
  correlation_id: string | null;
  causation_id: string | null;
  payload: { [key: string]: JsonValue };
};

export type EventListResult =
  | { ok: true; items: ResearchEvent[] }
  | { ok: false };

export const EVENT_PAGE_SIZE = 20;

export const emptyLedgerText =
  "The event ledger exists, but no events have yet been recorded.";

export const eventLoadErrorText = "The observatory could not load research events.";

export const emptyEventPageText = "No events are recorded on this page.";

export const emptyPayloadText = "No additional payload was recorded.";

export const causedEventsErrorText =
  "The observatory could not load events caused by this record.";

export const emptyCausedEventsText = "No later events record this event as their cause.";

export const missingCauseText = "No causing event was recorded.";

const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const EVENT_TYPE_PATTERN = /^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*){2,}$/;
const SUBJECT_TYPE_PATTERN = /^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*$/;
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

// Keep this list aligned with backend/app/domain/events.py.
// A normalized key is redacted when it contains one of these tokens.
// Normalization lowercases the name and removes every character that is not a letter or digit.
// The check applies to key names only. String values are not inspected.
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
  if (typeof value !== "string" || value.length < 10 || value.length > 64) {
    return null;
  }
  if (Number.isNaN(Date.parse(value))) {
    return null;
  }
  return value;
}

function canonicalKey(key: string): string {
  return key.toLowerCase().replace(/[^a-z0-9]/g, "");
}

function keyIsRestricted(key: string): boolean {
  const canonical = canonicalKey(key);
  if (!canonical) {
    return false;
  }
  return RESTRICTED_KEY_TOKENS.some((token) => canonical.includes(token));
}

function readJsonValue(
  value: unknown,
  depth: number,
): { ok: true; value: JsonValue } | { ok: false } {
  if (depth > 8) {
    return { ok: false };
  }
  if (value === null || typeof value === "boolean") {
    return { ok: true, value };
  }
  if (typeof value === "string") {
    if (value.length > 4000) {
      return { ok: false };
    }
    return { ok: true, value };
  }
  if (typeof value === "number") {
    if (!Number.isFinite(value)) {
      return { ok: false };
    }
    return { ok: true, value };
  }
  if (Array.isArray(value)) {
    if (value.length > 100) {
      return { ok: false };
    }
    const items: JsonValue[] = [];
    for (const item of value) {
      const read = readJsonValue(item, depth + 1);
      if (!read.ok) {
        return { ok: false };
      }
      items.push(read.value);
    }
    return { ok: true, value: items };
  }
  if (isRecord(value)) {
    const entries = Object.entries(value);
    if (entries.length > 50) {
      return { ok: false };
    }
    const record: { [key: string]: JsonValue } = {};
    for (const [key, item] of entries) {
      if (key.length > 120) {
        return { ok: false };
      }
      const read = readJsonValue(item, depth + 1);
      if (!read.ok) {
        return { ok: false };
      }
      record[key] = read.value;
    }
    return { ok: true, value: record };
  }
  return { ok: false };
}

function readPayload(value: unknown): { [key: string]: JsonValue } | null {
  const read = readJsonValue(value, 0);
  if (!read.ok || !isRecord(read.value)) {
    return null;
  }
  return read.value as { [key: string]: JsonValue };
}

export function parseEvent(item: unknown): ResearchEvent | null {
  if (!isRecord(item)) {
    return null;
  }
  const id = readUuid(item.id);
  const eventType =
    typeof item.event_type === "string" &&
    item.event_type.length <= 120 &&
    EVENT_TYPE_PATTERN.test(item.event_type)
      ? item.event_type
      : null;
  const schemaVersion =
    typeof item.schema_version === "number" &&
    Number.isInteger(item.schema_version) &&
    item.schema_version >= 1
      ? item.schema_version
      : null;
  const occurredAt = readTimestamp(item.occurred_at);
  const recordedAt = readTimestamp(item.recorded_at);
  const actorType = actorTypes.find((actor) => actor === item.actor_type) ?? null;
  const actorId =
    item.actor_id === null
      ? null
      : typeof item.actor_id === "string" &&
          item.actor_id.length > 0 &&
          item.actor_id.length <= 200
        ? item.actor_id
        : undefined;
  const subjectType =
    typeof item.subject_type === "string" &&
    item.subject_type.length <= 80 &&
    SUBJECT_TYPE_PATTERN.test(item.subject_type)
      ? item.subject_type
      : null;
  const subjectId = readOptionalUuid(item.subject_id);
  const correlationId = readOptionalUuid(item.correlation_id);
  const causationId = readOptionalUuid(item.causation_id);
  const payload = readPayload(item.payload);
  if (
    !id ||
    !eventType ||
    !schemaVersion ||
    !occurredAt ||
    !recordedAt ||
    !actorType ||
    actorId === undefined ||
    !subjectType ||
    subjectId === undefined ||
    correlationId === undefined ||
    causationId === undefined ||
    !payload
  ) {
    return null;
  }
  return {
    id,
    event_type: eventType,
    schema_version: schemaVersion,
    occurred_at: occurredAt,
    recorded_at: recordedAt,
    actor_type: actorType,
    actor_id: actorId,
    subject_type: subjectType,
    subject_id: subjectId,
    correlation_id: correlationId,
    causation_id: causationId,
    payload,
  };
}

export function parseEventList(body: unknown): EventListResult {
  if (!isRecord(body) || !Array.isArray(body.items)) {
    return { ok: false };
  }
  const items: ResearchEvent[] = [];
  for (const item of body.items) {
    const event = parseEvent(item);
    if (!event) {
      return { ok: false };
    }
    items.push(event);
  }
  return { ok: true, items };
}

export function parseEventCount(body: unknown): number | null {
  if (!isRecord(body) || typeof body.count !== "number") {
    return null;
  }
  if (!Number.isInteger(body.count) || body.count < 0) {
    return null;
  }
  return body.count;
}

export function parseEventPage(value: string | undefined): number {
  if (!value || !/^[1-9][0-9]{0,4}$/.test(value)) {
    return 1;
  }
  return Number(value);
}

export function visibleEvents<T>(items: readonly T[], pageSize: number): T[] {
  return items.slice(0, pageSize);
}

export function hasNextEventPage(count: number, pageSize: number): boolean {
  return count > pageSize;
}

export function eventCountText(count: number): string {
  if (count === 0) {
    return emptyLedgerText;
  }
  if (count === 1) {
    return "1 research event recorded.";
  }
  return `${count} research events recorded.`;
}

export function formatEventTimestamp(value: string): string | null {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return null;
  }
  const day = String(date.getUTCDate()).padStart(2, "0");
  const hours = String(date.getUTCHours()).padStart(2, "0");
  const minutes = String(date.getUTCMinutes()).padStart(2, "0");
  return `${day} ${MONTHS[date.getUTCMonth()]} ${date.getUTCFullYear()}, ${hours}:${minutes} UTC`;
}

export function actorLabel(actorType: ActorType): string {
  switch (actorType) {
    case "human":
      return "Human";
    case "agent":
      return "Agent";
    case "system":
      return "System";
    case "external":
      return "External";
  }
}

export function formatActor(actorType: ActorType, actorId: string | null): string {
  const label = actorLabel(actorType);
  return actorId ? `${label} · ${actorId}` : label;
}

export function formatSubject(subjectType: string, subjectId: string | null): string {
  return subjectId ? `${subjectType} · ${subjectId}` : subjectType;
}

export function redactPayload(value: JsonValue): JsonValue {
  if (Array.isArray(value)) {
    return value.map((item) => redactPayload(item));
  }
  if (isRecord(value)) {
    const redacted: { [key: string]: JsonValue } = {};
    for (const [key, item] of Object.entries(value)) {
      redacted[key] = keyIsRestricted(key) ? "[redacted]" : redactPayload(item);
    }
    return redacted;
  }
  return value;
}

export function displayPayload(payload: { [key: string]: JsonValue }): string {
  if (Object.keys(payload).length === 0) {
    return emptyPayloadText;
  }
  const redacted = redactPayload(payload);
  return JSON.stringify(redacted, null, 2);
}
