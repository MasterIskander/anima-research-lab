import type { ApiStatus, DatabaseStatus, LaboratoryStatus } from "@/lib/types";

export type StatusTone = "stable" | "critical" | "unknown" | "caution" | "plain";

export function toneClass(tone: StatusTone): { marker: string; text: string } {
  switch (tone) {
    case "stable":
      return { marker: "bg-accent", text: "text-accent" };
    case "critical":
      return { marker: "bg-critical", text: "text-critical" };
    case "unknown":
      return { marker: "bg-quiet", text: "text-quiet" };
    case "caution":
      return { marker: "bg-caution", text: "text-caution" };
    case "plain":
      return { marker: "bg-quiet", text: "text-foreground" };
  }
}

export function formatApi(api: ApiStatus): string {
  return api === "operational" ? "Operational" : "Unavailable";
}

export function formatDatabase(database: DatabaseStatus): string {
  if (database === "connected") {
    return "Connected";
  }
  if (database === "unavailable") {
    return "Unavailable";
  }
  return "Not observed";
}

export function formatEnvironment(environment: string | null): string {
  if (!environment) {
    return "Not reported";
  }
  return environment.toLocaleUpperCase("en-US");
}

export function apiTone(api: ApiStatus): StatusTone {
  return api === "operational" ? "stable" : "critical";
}

export function databaseTone(database: DatabaseStatus): StatusTone {
  if (database === "connected") {
    return "stable";
  }
  if (database === "unavailable") {
    return "critical";
  }
  return "unknown";
}

export function environmentTone(environment: string | null): StatusTone {
  return environment ? "plain" : "caution";
}

export function apiDetail(status: LaboratoryStatus): string {
  if (status.api === "unavailable") {
    return "The observatory could not reach the API.";
  }
  if (status.application) {
    return `Application ${status.application} responded.`;
  }
  return "The API responded.";
}

export function databaseDetail(status: LaboratoryStatus): string {
  if (status.database === "connected") {
    return "Readiness reported the database as connected.";
  }
  if (status.database === "not_observed") {
    return "Readiness was not checked because the API could not be reached.";
  }
  return "The readiness check did not report a connected database.";
}

export function environmentDetail(status: LaboratoryStatus): string {
  if (!status.environment) {
    return "The backend did not report an environment.";
  }
  return "Reported by the backend.";
}
