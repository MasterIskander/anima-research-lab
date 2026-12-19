import type { ReactNode } from "react";
import type { Metadata } from "next";
import Link from "next/link";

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
import { formatEventTimestamp } from "@/lib/events";
import { stringList, type JsonValue, type RunStep } from "@/lib/steps";
import { reviewDecisionLabel } from "@/lib/runs";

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
  const critic = stepItems.find((step) => step.role_key === "critic");
  const synthesizer = stepItems.find((step) => step.role_key === "synthesizer");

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
        <p className="mt-2 font-mono text-[11px] uppercase tracking-[0.14em] text-foreground">
          {demonstrationPhaseCopy[phase]}
        </p>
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

      <section aria-label="Research process">
        <h2 className="font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">
          Research process
        </h2>
        {steps.ok ? (
          stepItems.length > 0 ? (
            <ol className="mt-3 flex flex-col gap-px border border-line bg-line">
              {stepItems.map((step) => (
                <li key={step.id} className="bg-surface px-5 py-5">
                  <StepRecord step={step} version={demonstration.scenario_version} />
                </li>
              ))}
            </ol>
          ) : (
            <p className="mt-3 border border-line bg-surface px-5 py-5 text-sm leading-6 text-muted">
              No execution steps recorded yet.
            </p>
          )
        ) : (
          <p className="mt-3 border border-line bg-surface px-5 py-5 text-sm leading-6 text-muted">
            The observatory could not load execution steps.
          </p>
        )}
      </section>

      <section aria-label="Competing positions" className="grid gap-px border border-line bg-line md:grid-cols-2">
        {demonstration.positions.length > 0 ? (
          demonstration.positions.map((position) => (
            <article key={position.key} className="bg-surface px-5 py-5">
              <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">
                Position {position.key}
              </p>
              <h2 className="mt-2 text-lg text-foreground">{position.title}</h2>
              <p className="mt-3 text-sm leading-6 text-muted">{position.statement}</p>
              <p className="mt-4 font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">
                Limit
              </p>
              <p className="mt-2 text-sm leading-6 text-foreground">{position.limit}</p>
            </article>
          ))
        ) : (
          <p className="bg-surface px-5 py-5 text-sm leading-6 text-muted md:col-span-2">
            The two positions are recorded with the plan. They are not stored yet.
          </p>
        )}
      </section>

      <section aria-label="Critique" className="border border-line bg-surface px-5 py-5">
        <h2 className="font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">Critique</h2>
        <OutputBlock
          output={critic?.output_payload ?? null}
          empty="The critic has not recorded an objection yet."
        />
      </section>

      <section aria-label="Synthesis" className="border border-line bg-surface px-5 py-5">
        <h2 className="font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">Synthesis</h2>
        <OutputBlock
          output={synthesizer?.output_payload ?? null}
          empty="The synthesizer has not recorded a summary yet."
        />
        <PreservedDisagreement summary={demonstration.run?.result_summary ?? null} />
        {demonstration.run?.review_decision ? (
          <p className="mt-4 text-sm leading-6 text-foreground">
            Human review: {reviewDecisionLabel(demonstration.run.review_decision) ??
              demonstration.run.review_decision}
            . That decision closes the workflow. It does not establish the question.
          </p>
        ) : null}
        {demonstration.run?.failure_reason ? (
          <p className="mt-4 text-sm leading-6 text-critical">
            Failure reason: {demonstration.run.failure_reason}
          </p>
        ) : null}
      </section>

      <ProvenanceSection report={provenance} prepared={demonstration.run !== null} />

      <section aria-label="Audit trail" className="border border-line bg-surface px-5 py-5">
        <div className="flex flex-wrap items-baseline justify-between gap-3">
          <h2 className="font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">
            Audit trail
          </h2>
          {demonstration.run ? (
            <Link href={`/runs/${demonstration.run.id}`} className="text-sm text-accent hover:underline">
              Open the run record
            </Link>
          ) : null}
        </div>
        {events.ok ? (
          events.items.length > 0 ? (
            <ul className="mt-4 flex flex-col gap-3">
              {events.items.map((event) => (
                <li key={event.id} className="text-sm leading-6">
                  <Link href={`/events/${event.id}`} className="text-foreground hover:text-accent">
                    {event.event_type}
                  </Link>
                  <span className="mt-1 block font-mono text-[11px] text-quiet">
                    {formatEventTimestamp(event.occurred_at) ?? event.occurred_at}
                    {event.actor_id ? ` · ${event.actor_type}:${event.actor_id}` : ` · ${event.actor_type}`}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-4 text-sm leading-6 text-muted">No demonstration events recorded yet.</p>
          )
        ) : (
          <p className="mt-4 text-sm leading-6 text-muted">
            The observatory could not load the demonstration events.
          </p>
        )}
      </section>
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

function StepRecord({ step, version }: { step: RunStep; version: number }) {
  const scenarioVersion = step.execution_metadata.scenario_version;
  return (
    <div>
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h3 className="text-base text-foreground">
          {step.sequence}. {roleLabel[step.role_key] ?? step.role_key}
        </h3>
        <p className="font-mono text-[11px] uppercase tracking-[0.14em] text-quiet">{step.status}</p>
      </div>
      <p className="mt-2 text-sm text-muted">
        {step.agent.display_name} · {step.role.title} v{step.role.version}
      </p>
      <p className="mt-1 font-mono text-[11px] text-quiet">
        {step.provider_key} · {step.model_key} · profile v{step.model_profile_version}
        {typeof scenarioVersion === "number" ? ` · scenario v${scenarioVersion}` : ` · scenario v${version}`}
      </p>
      <p className="mt-2 font-mono text-[11px] text-quiet">
        {step.started_at ? (formatEventTimestamp(step.started_at) ?? step.started_at) : "Not started"}
        {" → "}
        {step.completed_at
          ? (formatEventTimestamp(step.completed_at) ?? step.completed_at)
          : "Not completed"}
      </p>
      {step.error_code ? (
        <p className="mt-3 text-sm text-critical">Error: {step.error_code}</p>
      ) : null}
      <OutputBlock output={step.output_payload} empty="No structured result stored for this step." />
    </div>
  );
}

function OutputBlock({
  output,
  empty,
}: {
  output: { [key: string]: JsonValue } | null;
  empty: string;
}) {
  if (!output) {
    return <p className="mt-4 text-sm leading-6 text-muted">{empty}</p>;
  }
  const findings = Array.isArray(output.findings)
    ? output.findings.flatMap((item) => {
        if (typeof item === "object" && item !== null && "statement" in item) {
          const statement = item.statement;
          return typeof statement === "string" ? [statement] : [];
        }
        return [];
      })
    : [];
  return (
    <div className="mt-4 flex flex-col gap-3 text-sm leading-6">
      {typeof output.summary === "string" ? <p className="text-foreground">{output.summary}</p> : null}
      {findings.map((statement) => (
        <p key={statement} className="text-muted">
          {statement}
        </p>
      ))}
      <NamedList label="Uncertainties" items={stringList(output.uncertainties)} />
      <NamedList label="Limitations" items={stringList(output.limitations)} />
      <NamedList label="Counterarguments" items={stringList(output.counterarguments)} />
      <NamedList label="Recommendations" items={stringList(output.recommendations)} />
      {output.simulation === true ? (
        <p className="font-mono text-[11px] uppercase tracking-[0.14em] text-caution">
          simulation · no source references
        </p>
      ) : null}
    </div>
  );
}

function NamedList({ label, items }: { label: string; items: string[] }) {
  if (items.length === 0) {
    return null;
  }
  return (
    <div>
      <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">{label}</p>
      <ul className="mt-1 flex flex-col gap-1">
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </div>
  );
}

function PreservedDisagreement({ summary }: { summary: { [key: string]: JsonValue } | null }) {
  const counters = summary ? stringListFromObjects(summary.counterarguments) : [];
  if (counters.length === 0) {
    return null;
  }
  return (
    <div className="mt-4">
      <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">
        Critic counterargument kept in the run summary
      </p>
      <ul className="mt-2 flex flex-col gap-2 text-sm leading-6 text-foreground">
        {counters.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </div>
  );
}

function stringListFromObjects(value: JsonValue | undefined): string[] {
  if (!Array.isArray(value)) {
    return [];
  }
  return value.flatMap((item) => {
    if (typeof item === "string") {
      return [item];
    }
    if (typeof item === "object" && item !== null && "text" in item && typeof item.text === "string") {
      return [item.text];
    }
    return [];
  });
}
