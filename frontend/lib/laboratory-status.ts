import type { LaboratoryStatus } from "@/lib/types";

export type UpstreamBody = {
  ok: boolean;
  body: unknown;
};

const TOKEN = /^[A-Za-z0-9][A-Za-z0-9._-]*$/;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function readToken(value: unknown, maxLength: number): string | null {
  if (typeof value !== "string") {
    return null;
  }

  const trimmed = value.trim();
  if (trimmed.length === 0 || trimmed.length > maxLength || !TOKEN.test(trimmed)) {
    return null;
  }

  return trimmed;
}

export function interpretLaboratoryStatus(
  health: UpstreamBody | null,
  ready: UpstreamBody | null,
): LaboratoryStatus {
  if (!health?.ok || !isRecord(health.body) || health.body.status !== "ok") {
    return {
      api: "unavailable",
      database: "not_observed",
      application: null,
      environment: null,
    };
  }

  const databaseConnected =
    ready !== null &&
    ready.ok &&
    isRecord(ready.body) &&
    ready.body.status === "ready" &&
    ready.body.database === "connected";

  return {
    api: "operational",
    database: databaseConnected ? "connected" : "unavailable",
    application: readToken(health.body.application, 80),
    environment: readToken(health.body.environment, 40),
  };
}
