import { cache } from "react";
import { connection } from "next/server";

import {
  interpretLaboratoryStatus,
  type UpstreamBody,
} from "@/lib/laboratory-status";
import {
  parseHypothesis,
  parseHypothesisList,
  parseProgrammeList,
  parseProject,
  parseProjectList,
  parseQuestion,
  parseQuestionList,
  type RecordResult,
  type RegistryResult,
  type ResearchHypothesis,
  type ResearchProgramme,
  type ResearchProject,
  type ResearchQuestion,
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

type FetchResult = UpstreamBody & { status: number };

async function fetchUpstream(path: string, maxChars = MAX_BODY_CHARS): Promise<FetchResult | null> {
  try {
    const response = await fetch(`${API_ORIGIN}${path}`, {
      cache: "no-store",
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    return {
      ok: response.ok,
      status: response.status,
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

export const getProject = cache(async (projectId: string): Promise<RecordResult<ResearchProject>> => {
  await connection();
  const upstream = await fetchUpstream(`/api/v1/projects/${projectId}`, MAX_REGISTRY_CHARS);
  if (!upstream) {
    return { ok: false, status: null };
  }
  if (!upstream.ok) {
    return { ok: false, status: upstream.status };
  }
  const record = parseProject(upstream.body);
  if (!record) {
    return { ok: false, status: upstream.status };
  }
  return { ok: true, record };
});

export const getQuestions = cache(async (): Promise<RegistryResult<ResearchQuestion>> => {
  await connection();
  const upstream = await fetchUpstream("/api/v1/questions", MAX_REGISTRY_CHARS);
  if (!upstream?.ok) {
    return { ok: false };
  }
  return parseQuestionList(upstream.body);
});

export const getProjectQuestions = cache(
  async (projectId: string): Promise<RegistryResult<ResearchQuestion>> => {
    await connection();
    const upstream = await fetchUpstream(
      `/api/v1/projects/${projectId}/questions`,
      MAX_REGISTRY_CHARS,
    );
    if (!upstream?.ok) {
      return { ok: false };
    }
    return parseQuestionList(upstream.body);
  },
);

export const getQuestion = cache(
  async (questionId: string): Promise<RecordResult<ResearchQuestion>> => {
    await connection();
    const upstream = await fetchUpstream(`/api/v1/questions/${questionId}`, MAX_REGISTRY_CHARS);
    if (!upstream) {
      return { ok: false, status: null };
    }
    if (!upstream.ok) {
      return { ok: false, status: upstream.status };
    }
    const record = parseQuestion(upstream.body);
    if (!record) {
      return { ok: false, status: upstream.status };
    }
    return { ok: true, record };
  },
);

export const getHypotheses = cache(async (): Promise<RegistryResult<ResearchHypothesis>> => {
  await connection();
  const upstream = await fetchUpstream("/api/v1/hypotheses", MAX_REGISTRY_CHARS);
  if (!upstream?.ok) {
    return { ok: false };
  }
  return parseHypothesisList(upstream.body);
});

export const getQuestionHypotheses = cache(
  async (questionId: string): Promise<RegistryResult<ResearchHypothesis>> => {
    await connection();
    const upstream = await fetchUpstream(
      `/api/v1/questions/${questionId}/hypotheses`,
      MAX_REGISTRY_CHARS,
    );
    if (!upstream?.ok) {
      return { ok: false };
    }
    return parseHypothesisList(upstream.body);
  },
);

export const getHypothesis = cache(
  async (hypothesisId: string): Promise<RecordResult<ResearchHypothesis>> => {
    await connection();
    const upstream = await fetchUpstream(
      `/api/v1/hypotheses/${hypothesisId}`,
      MAX_REGISTRY_CHARS,
    );
    if (!upstream) {
      return { ok: false, status: null };
    }
    if (!upstream.ok) {
      return { ok: false, status: upstream.status };
    }
    const record = parseHypothesis(upstream.body);
    if (!record) {
      return { ok: false, status: upstream.status };
    }
    return { ok: true, record };
  },
);
