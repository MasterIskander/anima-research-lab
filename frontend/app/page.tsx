import type { Metadata } from "next";

import { ActivityOverview } from "@/components/dashboard/ActivityOverview";
import { Principles } from "@/components/dashboard/Principles";
import { ProgrammeCard } from "@/components/dashboard/ProgrammeCard";
import { StatusOverview } from "@/components/dashboard/StatusOverview";
import {
  getAgents,
  getClaims,
  getEventCount,
  getEvidenceRecords,
  getHypotheses,
  getLaboratoryStatus,
  getModelProfiles,
  getProgrammes,
  getQuestions,
  getRuns,
} from "@/lib/api";
import { featuredProgramme } from "@/lib/registry";

export const metadata: Metadata = {
  title: "Overview",
};

export default async function OverviewPage() {
  const [status, programmes, questions, hypotheses, claims, evidence, eventCount, runs, agents, profiles] =
    await Promise.all([
      getLaboratoryStatus(),
      getProgrammes(),
      getQuestions(),
      getHypotheses(),
      getClaims(),
      getEvidenceRecords(),
      getEventCount(),
      getRuns(),
      getAgents(),
      getModelProfiles(),
    ]);
  const programme = programmes.ok ? featuredProgramme(programmes.items) : null;

  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-8 md:gap-10">
      <header className="max-w-2xl">
        <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-accent">
          Observatory
        </p>
        <h1 className="mt-2 text-3xl font-medium tracking-tight text-foreground">
          Laboratory state
        </h1>
        <p className="mt-3 text-sm leading-6 text-muted">
          The observatory shows the backend, the database, and the registers that exist.
          It does not fill gaps with estimates.
        </p>
      </header>
      <StatusOverview status={status} />
      <ProgrammeCard programme={programme} error={!programmes.ok} />
      <ActivityOverview
        questionCount={questions.ok ? questions.items.length : null}
        hypothesisCount={hypotheses.ok ? hypotheses.items.length : null}
        claimCount={claims.ok ? claims.items.length : null}
        evidenceCount={evidence.ok ? evidence.items.length : null}
        eventCount={eventCount}
        runCount={runs.ok ? runs.items.length : null}
        agentCount={agents.ok ? agents.items.length : null}
        profileCount={profiles.ok ? profiles.items.length : null}
      />
      <Principles />
    </div>
  );
}
