import { cache } from "react";
import { connection } from "next/server";

import {
  interpretLaboratoryStatus,
  type UpstreamBody,
} from "@/lib/laboratory-status";
import {
  parseClaimEvidenceList,
  parseClaimList,
  parseEvidenceClaimList,
  parseEvidenceList,
  parseHypothesis,
  parseHypothesisList,
  parseProgrammeList,
  parseProject,
  parseProjectList,
  parseQuestion,
  parseQuestionList,
  type ClaimEvidenceLink,
  type EvidenceClaimLink,
  type RecordResult,
  type RegistryResult,
  type ResearchClaim,
  type ResearchEvidenceRecord,
  type ResearchHypothesis,
  type ResearchProgramme,
  type ResearchProject,
  type ResearchQuestion,
} from "@/lib/registry";
import {
  parseEventCount,
  parseEventList,
  type ResearchEvent,
} from "@/lib/events";
import { parseAgentList, parseRoleList, type ResearchAgent, type ResearchRole } from "@/lib/agents";
import { parseModelProfileList, type ModelProfile } from "@/lib/profiles";
import { parseRunList, type ResearchRun } from "@/lib/runs";
import { parseRunStepList, type RunStep } from "@/lib/steps";
import { parseDemonstration, type DemonstrationRecord } from "@/lib/demonstration";
import { parseProvenance, type ProvenanceReport } from "@/lib/provenance";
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

export const getClaims = cache(async (): Promise<RegistryResult<ResearchClaim>> => {
  await connection();
  const upstream = await fetchUpstream("/api/v1/claims", MAX_REGISTRY_CHARS);
  if (!upstream?.ok) {
    return { ok: false };
  }
  return parseClaimList(upstream.body);
});

export const getQuestionClaims = cache(
  async (questionId: string): Promise<RegistryResult<ResearchClaim>> => {
    await connection();
    const upstream = await fetchUpstream(
      `/api/v1/questions/${questionId}/claims`,
      MAX_REGISTRY_CHARS,
    );
    if (!upstream?.ok) {
      return { ok: false };
    }
    return parseClaimList(upstream.body);
  },
);

export const getClaim = cache(async (claimId: string): Promise<RecordResult<ResearchClaim>> => {
  await connection();
  const upstream = await fetchUpstream(`/api/v1/claims/${claimId}`, MAX_REGISTRY_CHARS);
  if (!upstream) {
    return { ok: false, status: null };
  }
  if (!upstream.ok) {
    return { ok: false, status: upstream.status };
  }
  const parsed = parseClaimList({ items: [upstream.body] });
  if (!parsed.ok || !parsed.items[0]) {
    return { ok: false, status: upstream.status };
  }
  return { ok: true, record: parsed.items[0] };
});

export const getClaimEvidence = cache(
  async (claimId: string): Promise<RegistryResult<ClaimEvidenceLink>> => {
    await connection();
    const upstream = await fetchUpstream(`/api/v1/claims/${claimId}/evidence`, MAX_REGISTRY_CHARS);
    if (!upstream?.ok) {
      return { ok: false };
    }
    return parseClaimEvidenceList(upstream.body);
  },
);

export const getEvidenceRecords = cache(
  async (): Promise<RegistryResult<ResearchEvidenceRecord>> => {
    await connection();
    const upstream = await fetchUpstream("/api/v1/evidence", MAX_REGISTRY_CHARS);
    if (!upstream?.ok) {
      return { ok: false };
    }
    return parseEvidenceList(upstream.body);
  },
);

export const getEvidenceRecord = cache(
  async (evidenceId: string): Promise<RecordResult<ResearchEvidenceRecord>> => {
    await connection();
    const upstream = await fetchUpstream(`/api/v1/evidence/${evidenceId}`, MAX_REGISTRY_CHARS);
    if (!upstream) {
      return { ok: false, status: null };
    }
    if (!upstream.ok) {
      return { ok: false, status: upstream.status };
    }
    const parsed = parseEvidenceList({ items: [upstream.body] });
    if (!parsed.ok || !parsed.items[0]) {
      return { ok: false, status: upstream.status };
    }
    return { ok: true, record: parsed.items[0] };
  },
);

export const getEvidenceClaims = cache(
  async (evidenceId: string): Promise<RegistryResult<EvidenceClaimLink>> => {
    await connection();
    const upstream = await fetchUpstream(
      `/api/v1/evidence/${evidenceId}/claims`,
      MAX_REGISTRY_CHARS,
    );
    if (!upstream?.ok) {
      return { ok: false };
    }
    return parseEvidenceClaimList(upstream.body);
  },
);

export const getEventCount = cache(async (): Promise<number | null> => {
  await connection();
  const upstream = await fetchUpstream("/api/v1/events/count");
  if (!upstream?.ok) {
    return null;
  }
  return parseEventCount(upstream.body);
});

export const getEvents = cache(
  async (limit?: number, offset?: number): Promise<RegistryResult<ResearchEvent>> => {
    await connection();
    const params = new URLSearchParams();
    if (limit !== undefined) {
      params.set("limit", String(limit));
    }
    if (offset !== undefined && offset > 0) {
      params.set("offset", String(offset));
    }
    const query = params.toString();
    const upstream = await fetchUpstream(
      query ? `/api/v1/events?${query}` : "/api/v1/events",
      MAX_REGISTRY_CHARS,
    );
    if (!upstream?.ok) {
      return { ok: false };
    }
    return parseEventList(upstream.body);
  },
);

export const getEvent = cache(async (eventId: string): Promise<RecordResult<ResearchEvent>> => {
  await connection();
  const upstream = await fetchUpstream(`/api/v1/events/${eventId}`, MAX_REGISTRY_CHARS);
  if (!upstream) {
    return { ok: false, status: null };
  }
  if (!upstream.ok) {
    return { ok: false, status: upstream.status };
  }
  const parsed = parseEventList({ items: [upstream.body] });
  if (!parsed.ok || !parsed.items[0]) {
    return { ok: false, status: upstream.status };
  }
  return { ok: true, record: parsed.items[0] };
});

export const getCausedEvents = cache(
  async (eventId: string): Promise<RegistryResult<ResearchEvent>> => {
    await connection();
    const upstream = await fetchUpstream(
      `/api/v1/events/${eventId}/caused-events?limit=100`,
      MAX_REGISTRY_CHARS,
    );
    if (!upstream?.ok) {
      return { ok: false };
    }
    return parseEventList(upstream.body);
  },
);

export const getRuns = cache(
  async (limit?: number, offset?: number): Promise<RegistryResult<ResearchRun>> => {
    await connection();
    const params = new URLSearchParams();
    if (limit !== undefined) {
      params.set("limit", String(limit));
    }
    if (offset !== undefined && offset > 0) {
      params.set("offset", String(offset));
    }
    const query = params.toString();
    const upstream = await fetchUpstream(
      query ? `/api/v1/runs?${query}` : "/api/v1/runs",
      MAX_REGISTRY_CHARS,
    );
    if (!upstream?.ok) {
      return { ok: false };
    }
    return parseRunList(upstream.body);
  },
);

export const getRun = cache(async (runId: string): Promise<RecordResult<ResearchRun>> => {
  await connection();
  const upstream = await fetchUpstream(`/api/v1/runs/${runId}`, MAX_REGISTRY_CHARS);
  if (!upstream) {
    return { ok: false, status: null };
  }
  if (!upstream.ok) {
    return { ok: false, status: upstream.status };
  }
  const parsed = parseRunList({ items: [upstream.body] });
  if (!parsed.ok || !parsed.items[0]) {
    return { ok: false, status: upstream.status };
  }
  return { ok: true, record: parsed.items[0] };
});

export const getQuestionRuns = cache(
  async (questionId: string): Promise<RegistryResult<ResearchRun>> => {
    await connection();
    const upstream = await fetchUpstream(
      `/api/v1/questions/${questionId}/runs`,
      MAX_REGISTRY_CHARS,
    );
    if (!upstream?.ok) {
      return { ok: false };
    }
    return parseRunList(upstream.body);
  },
);

export const getDemonstration = cache(async (): Promise<RecordResult<DemonstrationRecord>> => {
  await connection();
  const upstream = await fetchUpstream("/api/v1/demonstration", MAX_REGISTRY_CHARS);
  if (!upstream) {
    return { ok: false, status: null };
  }
  if (!upstream.ok) {
    return { ok: false, status: upstream.status };
  }
  const record = parseDemonstration(upstream.body);
  if (!record) {
    return { ok: false, status: upstream.status };
  }
  return { ok: true, record };
});

export const getProvenance = cache(async (runId: string): Promise<RecordResult<ProvenanceReport>> => {
  await connection();
  const upstream = await fetchUpstream(`/api/v1/runs/${runId}/provenance`, MAX_REGISTRY_CHARS);
  if (!upstream) {
    return { ok: false, status: null };
  }
  if (!upstream.ok) {
    return { ok: false, status: upstream.status };
  }
  const record = parseProvenance(upstream.body);
  if (!record) {
    return { ok: false, status: upstream.status };
  }
  return { ok: true, record };
});

export const getRunSteps = cache(async (runId: string): Promise<RegistryResult<RunStep>> => {
  await connection();
  const upstream = await fetchUpstream(`/api/v1/runs/${runId}/steps`, MAX_REGISTRY_CHARS);
  if (!upstream?.ok) {
    return { ok: false };
  }
  return parseRunStepList(upstream.body);
});

export const getRunEvents = cache(
  async (runId: string, limit?: number): Promise<RegistryResult<ResearchEvent>> => {
    await connection();
    const path =
      limit === undefined
        ? `/api/v1/runs/${runId}/events`
        : `/api/v1/runs/${runId}/events?limit=${limit}`;
    const upstream = await fetchUpstream(path, MAX_REGISTRY_CHARS);
    if (!upstream?.ok) {
      return { ok: false };
    }
    return parseEventList(upstream.body);
  },
);

export const getAgents = cache(async (): Promise<RegistryResult<ResearchAgent>> => {
  await connection();
  const upstream = await fetchUpstream("/api/v1/agents", MAX_REGISTRY_CHARS);
  if (!upstream?.ok) {
    return { ok: false };
  }
  return parseAgentList(upstream.body);
});

export const getModelProfiles = cache(async (): Promise<RegistryResult<ModelProfile>> => {
  await connection();
  const upstream = await fetchUpstream("/api/v1/model-profiles", MAX_REGISTRY_CHARS);
  if (!upstream?.ok) {
    return { ok: false };
  }
  return parseModelProfileList(upstream.body);
});

export const getRoles = cache(async (): Promise<RegistryResult<ResearchRole>> => {
  await connection();
  const upstream = await fetchUpstream("/api/v1/roles", MAX_REGISTRY_CHARS);
  if (!upstream?.ok) {
    return { ok: false };
  }
  return parseRoleList(upstream.body);
});
