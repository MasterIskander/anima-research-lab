import { cache } from "react";
import { connection } from "next/server";

import {
  interpretLaboratoryStatus,
  type UpstreamBody,
} from "@/lib/laboratory-status";
import {
  parseProgrammeList,
  parseProjectList,
  type RegistryResult,
  type ResearchProgramme,
  type ResearchProject,
} from "@/lib/registry";
import type { LaboratoryStatus } from "@/lib/types";

// Compose service DNS. Set ANIMA_INTERNAL_API_URL when the API is not named `backend`.
const API_ORIGIN = process.env.ANIMA_INTERNAL_API_URL ?? "http://backend:8000";
const TIMEOUT_MS = 4000;
const MAX_BODY_CHARS = 4096;
const MAX_REGISTRY_CHARS = 65536;

async function readJson(response: Response, maxChars: number): Promise<unknown> {
  try {
    const text = await response.text();
    if (text.length > maxChars) {
      return null;
    }
    return JSON.parse(text) as unknown;
  } catch {
    return null;
  }
}

async function fetchUpstream(path: string, maxChars = MAX_BODY_CHARS): Promise<UpstreamBody | null> {
  try {
    const response = await fetch(`${API_ORIGIN}${path}`, {
      cache: "no-store",
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    return {
      ok: response.ok,
      body: await readJson(response, maxChars),
    };
  } catch {
    return null;
  }
}

export async function loadLaboratoryStatus(): Promise<LaboratoryStatus> {
  const health = await fetchUpstream("/health");
  if (!health?.ok) {
    return interpretLaboratoryStatus(health, null);
  }

  const ready = await fetchUpstream("/ready");
  return interpretLaboratoryStatus(health, ready);
}

export const getLaboratoryStatus = cache(async (): Promise<LaboratoryStatus> => {
  await connection();
  return loadLaboratoryStatus();
});

export const getProgrammes = cache(async (): Promise<RegistryResult<ResearchProgramme>> => {
  await connection();
  const upstream = await fetchUpstream("/api/v1/programmes", MAX_REGISTRY_CHARS);
  if (!upstream?.ok) {
    return { ok: false };
  }
  return parseProgrammeList(upstream.body);
});

export const getProjects = cache(async (): Promise<RegistryResult<ResearchProject>> => {
  await connection();
  const upstream = await fetchUpstream("/api/v1/projects", MAX_REGISTRY_CHARS);
  if (!upstream?.ok) {
    return { ok: false };
  }
  return parseProjectList(upstream.body);
});
