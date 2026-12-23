const UUID_PATTERN =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export type WriteRouteKind = "privileged" | "open" | "rejected";

export type PrivilegedWriteDecision =
  | { ok: true }
  | { ok: false; status: number; detail: string };

export function classifyWriteRoute(method: string, path: string[]): WriteRouteKind {
  if (method !== "POST" && method !== "PATCH") {
    return "open";
  }
  if (path[0] !== "agents") {
    return "open";
  }
  if (method === "POST" && path.length === 1) {
    return "privileged";
  }
  if (method === "PATCH" && path.length === 2 && isUuid(path[1])) {
    return "privileged";
  }
  if (
    method === "POST" &&
    path.length === 3 &&
    isUuid(path[1]) &&
    (path[2] === "activate" || path[2] === "deactivate")
  ) {
    return "privileged";
  }
  return "rejected";
}

export function readTrustedOrigin(value: string | undefined): string | null {
  if (typeof value !== "string" || value.trim() !== value || value === "") {
    return null;
  }
  try {
    const parsed = new URL(value);
    if (parsed.origin !== value) {
      return null;
    }
    if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
      return null;
    }
    return parsed.origin;
  } catch {
    return null;
  }
}

export function authorizePrivilegedWrite(options: {
  originHeader: string | null;
  hostHeader: string | null;
  publicOrigin: string | undefined;
}): PrivilegedWriteDecision {
  const trusted = readTrustedOrigin(options.publicOrigin);
  if (!trusted) {
    return {
      ok: false,
      status: 503,
      detail: "Agent management origin is not configured",
    };
  }
  if (!options.originHeader) {
    return { ok: false, status: 403, detail: "Origin is required" };
  }
  const requestOrigin = readTrustedOrigin(options.originHeader);
  if (!requestOrigin) {
    return { ok: false, status: 403, detail: "Origin is invalid" };
  }
  if (requestOrigin !== trusted) {
    return { ok: false, status: 403, detail: "Origin is not allowed" };
  }
  const expectedHost = new URL(trusted).host;
  if (!options.hostHeader || options.hostHeader !== expectedHost) {
    return { ok: false, status: 403, detail: "Host is not allowed" };
  }
  return { ok: true };
}

export function shouldAttachOperatorToken(method: string, path: string[]): boolean {
  return classifyWriteRoute(method, path) === "privileged";
}

function isUuid(value: string | undefined): boolean {
  return typeof value === "string" && UUID_PATTERN.test(value);
}
