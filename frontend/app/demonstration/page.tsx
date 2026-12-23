import type { ReactNode } from "react";
import type { Metadata } from "next";

import { DemonstrationLive } from "./DemonstrationLive";
import { getDemonstration, getProvenance, getRunEvents, getRunSteps } from "@/lib/api";
import {
  linkStatusLabel,
  provenanceKindLabel,
  provenanceLoadErrorText,
  sourceStatusLabel,
  type ProvenanceReport,
  type ProvenanceStatement,
} from "@/lib/provenance";
import {
  demonstrationLoadErrorText,
  demonstrationPhase,
  demonstrationPhaseCopy,
  type DemonstrationParticipant,
} from "@/lib/demonstration";

export const metadata: Metadata = {
  title: "PROJECT SENTIENCE demonstration",
};

const roleLabel: Record<string, string> = {
  explorer: "Explorer",
  analyst: "Analyst",
  critic: "Critic",
  synthesizer: "Synthesizer",
};

export default async function DemonstrationPage() {
  const loaded = await getDemonstration();
  if (!loaded.ok) {
    return (
      <div className="mx-auto w-full max-w-6xl border border-line bg-surface px-5 py-5">
        <p className="text-sm leading-6 text-muted">{demonstrationLoadErrorText}</p>
      </div>
    );
  }

  const demonstration = loaded.record;
  const phase = demonstrationPhase(demonstration.run?.status ?? null);
  const provenance = demonstration.run ? await getProvenance(demonstration.run.id) : null;
  const steps = demonstration.run ? await getRunSteps(demonstration.run.id) : { ok: true as const, items: [] };
  const events = demonstration.run
    ? await getRunEvents(demonstration.run.id, 100)
    : { ok: true as const, items: [] };
  const stepItems = steps.ok ? steps.items : [];

  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-6">
      <header className="max-w-3xl">
        <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-accent">
          {demonstration.programme_title}
        </p>
        <h1 className="mt-2 text-3xl font-medium tracking-tight text-foreground">
          First research demonstration
        </h1>
        <p className="mt-3 text-sm leading-6 text-muted">{demonstration.question_title}</p>
        <p className="mt-3 text-sm leading-6 text-quiet">{demonstration.question_description}</p>
        <p className="mt-4 font-mono text-[11px] uppercase tracking-[0.14em] text-caution">
          Simulation / MockProvider
        </p>
        {demonstration.run ? null : (
          <p className="mt-2 font-mono text-[11px] uppercase tracking-[0.14em] text-foreground">
            {demonstrationPhaseCopy[phase]}
          </p>
        )}
        {demonstration.run ? (
          <p className="mt-3 text-sm leading-6 text-muted">{demonstration.run.objective}</p>
        ) : (
          <p className="mt-3 text-sm leading-6 text-muted">
            The demonstration has not been prepared. No agent results are stored yet.
          </p>
        )}
      </header>

      <section aria-label="Simulation limits" className="border border-line bg-surface px-5 py-5">
        <h2 className="font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">
          What this cycle is not
        </h2>
        <ul className="mt-4 flex flex-col gap-3">
          {demonstration.notices.map((notice) => (
            <li key={notice} className="text-sm leading-6 text-muted">
              {notice}
            </li>
          ))}
        </ul>
      </section>

      <section aria-label="Agents">
        <h2 className="font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">Agents</h2>
        <div className="mt-3 grid gap-px border border-line bg-line md:grid-cols-2">
          {demonstration.participants.map((participant) => (
            <AgentCard key={participant.slug} participant={participant} />
          ))}
        </div>
      </section>

      {demonstration.run ? (
        <DemonstrationLive
          run={demonstration.run}
          scenarioVersion={demonstration.scenario_version}
          initialSteps={stepItems}
          initialEvents={events.ok ? events.items : []}
          positions={demonstration.positions}
        >
          <ProvenanceSection report={provenance} prepared />
        </DemonstrationLive>
      ) : (
        <>
          <section aria-label="Research process">
            <h2 className="font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">
              Research process
            </h2>
            <p className="mt-3 border border-line bg-surface px-5 py-5 text-sm leading-6 text-muted">
              No execution steps recorded yet.
            </p>
          </section>
          <section aria-label="Competing positions" className="grid gap-px border border-line bg-line md:grid-cols-2">
            <p className="bg-surface px-5 py-5 text-sm leading-6 text-muted md:col-span-2">
              The two positions are recorded with the plan. They are not stored yet.
            </p>
          </section>
          <ProvenanceSection report={provenance} prepared={false} />
        </>
      )}
    </div>
  );
}

function ProvenanceSection({
  report,
  prepared,
}: {
  report: { ok: true; record: ProvenanceReport } | { ok: false; status: number | null } | null;
  prepared: boolean;
}) {
  return (
    <section aria-label="Research provenance" className="border border-line bg-surface px-5 py-5">
      <h2 className="font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">
        Research provenance
      </h2>
      {!prepared ? (
        <p className="mt-4 text-sm leading-6 text-muted">
          Provenance is available after a demonstration run is stored.
        </p>
      ) : report === null || !report.ok ? (
        <p className="mt-4 text-sm leading-6 text-muted">{provenanceLoadErrorText}</p>
      ) : (
        <ProvenanceChain report={report.record} />
      )}
    </section>
  );
}

function ProvenanceChain({ report }: { report: ProvenanceReport }) {
  return (
    <div className="mt-4 flex flex-col gap-5">
      <p className="text-sm leading-6 text-muted">{report.notice}</p>
      <ProvenanceBlock title="1. Research question" kind="recorded">
        <p className="text-sm leading-6 text-foreground">{report.question.title}</p>
      </ProvenanceBlock>
      <ProvenanceBlock title="2. Competing positions" kind={provenanceKindLabel.SCENARIO_ASSUMPTION}>
        {report.positions.length === 0 ? (
          <p className="text-sm leading-6 text-muted">Not established</p>
        ) : (
          report.positions.map((position) => (
            <p key={position.id} className="text-sm leading-6 text-foreground">
              {position.title}. {position.statement} Limit: {position.limit}
              {position.scenario_version ? ` Scenario v${position.scenario_version}.` : ""}
            </p>
          ))
        )}
      </ProvenanceBlock>
      <ProvenanceBlock title="3. Supporting arguments" kind="Arguments and interpretations">
        <p className="text-sm leading-6 text-muted">
          Sources: {sourceStatusLabel(report.sources.status)}
        </p>
        {report.arguments.length === 0 ? (
          <p className="mt-2 text-sm leading-6 text-muted">Not established</p>
        ) : (
          report.arguments.map((item) => <Statement key={item.id} item={item} />)
        )}
      </ProvenanceBlock>
      <ProvenanceBlock title="4. Critical review" kind={provenanceKindLabel.CRITIQUE}>
        {report.critique.length === 0 ? (
          <p className="text-sm leading-6 text-muted">Not established</p>
        ) : (
          report.critique.map((item) => <Statement key={item.id} item={item} />)
        )}
      </ProvenanceBlock>
      <ProvenanceBlock title="5. Synthesis" kind={provenanceKindLabel.INTERPRETATION}>
        {report.synthesis ? (
          <>
            <p className="text-sm leading-6 text-foreground">{report.synthesis.text}</p>
            <OriginLine origin={report.synthesis.origin} />
            <p className="mt-2 text-sm leading-6 text-muted">
              Earlier steps received: {linkStatusLabel(report.synthesis.based_on_status)}
              {report.synthesis.based_on_step_ids.length > 0
                ? ` · ${report.synthesis.based_on_step_ids.join(", ")}`
                : ""}
            </p>
          </>
        ) : (
          <p className="text-sm leading-6 text-muted">Not established</p>
        )}
      </ProvenanceBlock>
      <ProvenanceBlock title="6. Final conclusion" kind={provenanceKindLabel.INTERPRETATION}>
        {report.conclusion ? (
          <>
            <p className="text-sm leading-6 text-foreground">{report.conclusion.text}</p>
            <p className="mt-2 text-sm leading-6 text-muted">
              Linked to synthesis: {linkStatusLabel(report.conclusion.synthesis_status)}
              {report.conclusion.synthesis_reason ? ` · ${report.conclusion.synthesis_reason}` : ""}.
              Sources: {sourceStatusLabel(report.conclusion.source_status)}.
            </p>
            {report.conclusion.counterarguments.map((item) => (
              <p key={item.text} className="mt-2 text-sm leading-6 text-foreground">
                Kept counterargument: {item.text}
              </p>
            ))}
          </>
        ) : (
          <p className="text-sm leading-6 text-muted">Not established</p>
        )}
      </ProvenanceBlock>
      {report.unclassified.length > 0 ? (
        <ProvenanceBlock title="Unclassified statements" kind={provenanceKindLabel.UNCLASSIFIED}>
          {report.unclassified.map((item) => (
            <Statement key={item.id} item={item} />
          ))}
        </ProvenanceBlock>
      ) : null}
      <ProvenanceBlock title="7. Human decision" kind={provenanceKindLabel.HUMAN_DECISION}>
        {report.human_decision ? (
          <p className="text-sm leading-6 text-foreground">
            {report.human_decision.decision}
            {report.human_decision.reviewer_id
              ? ` · stored actor id ${report.human_decision.reviewer_id}`
              : ""}
            {` · ${linkStatusLabel(report.human_decision.status)}`}. The actor id is not a verified
            identity. This decision does not establish the question.
          </p>
        ) : (
          <p className="text-sm leading-6 text-muted">Not established</p>
        )}
      </ProvenanceBlock>
      {report.gaps.length > 0 ? (
        <div>
          <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">
            Missing or unestablished links
          </p>
          <ul className="mt-2 flex flex-col gap-1">
            {report.gaps.map((gap) => (
              <li key={gap} className="text-sm leading-6 text-muted">
                {gap}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  );
}

function ProvenanceBlock({
  title,
  kind,
  children,
}: {
  title: string;
  kind: string;
  children: ReactNode;
}) {
  return (
    <div>
      <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">{title}</p>
      <p className="mt-1 font-mono text-[11px] uppercase tracking-[0.14em] text-caution">{kind}</p>
      <div className="mt-2 flex flex-col gap-3">{children}</div>
    </div>
  );
}

function Statement({ item }: { item: ProvenanceStatement }) {
  return (
    <div>
      <p className="font-mono text-[11px] uppercase tracking-[0.14em] text-caution">
        {provenanceKindLabel[item.kind]}
      </p>
      <p className="mt-1 text-sm leading-6 text-foreground">{item.text}</p>
      <OriginLine origin={item.origin} />
      <p className="mt-1 text-sm leading-6 text-muted">
        Positions in the recorded input:{" "}
        {item.input_position_keys.length > 0 ? item.input_position_keys.join(", ") : "none"}. Support
        for a position: {linkStatusLabel(item.supports_position_status)}. Earlier steps received:{" "}
        {linkStatusLabel(item.based_on_status)}. Criticized argument:{" "}
        {linkStatusLabel(item.target_status)}.
      </p>
    </div>
  );
}

function OriginLine({ origin }: { origin: ProvenanceStatement["origin"] }) {
  return (
    <p className="mt-1 font-mono text-[11px] text-quiet">
      {origin.agent_name} · {origin.role_key} v{origin.role_version} · step {origin.sequence} ·{" "}
      {origin.provider_key} · {origin.model_key} · profile v{origin.model_profile_version}
      {origin.scenario_version ? ` · scenario v${origin.scenario_version}` : ""}
    </p>
  );
}

function AgentCard({ participant }: { participant: DemonstrationParticipant }) {
  return (
    <article className="bg-surface px-5 py-5">
      <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">
        {roleLabel[participant.role_key] ?? participant.role_key}
      </p>
      <h3 className="mt-2 text-base text-foreground">
        {participant.display_name ?? participant.slug}
      </h3>
      <p className="mt-2 text-sm leading-6 text-muted">
        {participant.status ? `Registered · ${participant.status}` : "Not registered"}
      </p>
      {participant.description ? (
        <p className="mt-3 text-sm leading-6 text-foreground">{participant.description}</p>
      ) : null}
      {participant.task ? (
        <p className="mt-3 text-sm leading-6 text-muted">Task: {participant.task}</p>
      ) : null}
      {participant.provider_key ? (
        <p className="mt-3 font-mono text-[11px] text-quiet">
          {participant.provider_key} · {participant.model_key} · profile v
          {participant.model_profile_version}
        </p>
      ) : null}
    </article>
  );
}
