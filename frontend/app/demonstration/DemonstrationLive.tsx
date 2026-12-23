"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import Link from "next/link";

import {
  demonstrationPhase,
  demonstrationPhaseCopy,
  parseDemonstration,
  type DemonstrationPosition,
  type DemonstrationRun,
} from "@/lib/demonstration";
import { formatEventTimestamp, parseEventList, type ResearchEvent } from "@/lib/events";
import {
  appendStreamEvent,
  createRefreshGate,
  isTerminalStatus,
  openRunStream,
  refreshLiveRecords,
  restEventToStreamEvent,
  shouldRefreshRecords,
  stepProgressLabel,
  type ConnectionState,
  type StreamEvent,
} from "@/lib/live";
import { reviewDecisionLabel } from "@/lib/runs";
import { parseRunStepList, stringList, type JsonValue, type RunStep } from "@/lib/steps";

const roleLabel: Record<string, string> = {
  explorer: "Explorer",
  analyst: "Analyst",
  critic: "Critic",
  synthesizer: "Synthesizer",
};

export function DemonstrationLive({
  run,
  scenarioVersion,
  initialSteps,
  initialEvents,
  positions,
  children,
}: {
  run: DemonstrationRun;
  scenarioVersion: number;
  initialSteps: RunStep[];
  initialEvents: ResearchEvent[];
  positions: DemonstrationPosition[];
  children?: ReactNode;
}) {
  const [status, setStatus] = useState(run.status);
  const [reviewDecision, setReviewDecision] = useState(run.review_decision);
  const [failureReason, setFailureReason] = useState(run.failure_reason);
  const [resultSummary, setResultSummary] = useState(run.result_summary);
  const [steps, setSteps] = useState(initialSteps);
  const [events, setEvents] = useState<StreamEvent[]>(() =>
    initialEvents.reduce<StreamEvent[]>((current, event) => appendStreamEvent(current, restEventToStreamEvent(event)), []),
  );
  const [connection, setConnection] = useState<ConnectionState>("Connecting");
  const statusRef = useRef(status);
  const refreshGate = useRef(createRefreshGate());

  useEffect(() => {
    statusRef.current = status;
  }, [status]);

  useEffect(() => {
    const gate = refreshGate.current;
    const stop = openRunStream({
      runId: run.id,
      researchStatus: () => statusRef.current,
      onConnection: setConnection,
      onLive: () => {
        void refreshRecords(
          run.id,
          {
            setStatus,
            setReviewDecision,
            setFailureReason,
            setResultSummary,
            setSteps,
            setEvents,
          },
          gate,
        );
      },
      onEvent: (event) => {
        gate.next();
        setEvents((current) => appendStreamEvent(current, event));
        if (event.to_status) {
          setStatus(event.to_status);
        }
        if (event.review_decision) {
          setReviewDecision(event.review_decision);
        }
        if (event.reason) {
          setFailureReason(event.reason);
        }
        if (shouldRefreshRecords(event)) {
          void refreshRecords(
            run.id,
            {
              setStatus,
              setReviewDecision,
              setFailureReason,
              setResultSummary,
              setSteps,
              setEvents,
            },
            gate,
          );
        }
      },
    });
    return stop;
  }, [run.id]);

  const phase = demonstrationPhase(status);
  const critic = steps.find((step) => step.role_key === "critic");
  const synthesizer = steps.find((step) => step.role_key === "synthesizer");
  const newestFirst = [...events].reverse();

  return (
    <>
      <p className="font-mono text-[11px] uppercase tracking-[0.14em] text-foreground">
        {demonstrationPhaseCopy[phase]}
      </p>
      <p className="mt-2 font-mono text-[11px] uppercase tracking-[0.14em] text-quiet">
        Connection: {connection}
      </p>
      <p className="mt-1 text-sm leading-6 text-muted">
        Connection state is separate from the research run. A lost stream does not mean the run
        stopped.
      </p>

      <section aria-label="Research process">
        <h2 className="font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">
          Research process
        </h2>
        {steps.length > 0 ? (
          <ol className="mt-3 flex flex-col gap-px border border-line bg-line">
            {steps.map((step) => (
              <li key={step.id} className="bg-surface px-5 py-5">
                <StepRecord
                  step={step}
                  version={scenarioVersion}
                  progress={stepProgressLabel(events, step.id)}
                />
              </li>
            ))}
          </ol>
        ) : (
          <p className="mt-3 border border-line bg-surface px-5 py-5 text-sm leading-6 text-muted">
            No execution steps recorded yet.
          </p>
        )}
      </section>

      <section aria-label="Competing positions" className="grid gap-px border border-line bg-line md:grid-cols-2">
        {positions.length > 0 ? (
          positions.map((position) => (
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
        <PreservedDisagreement summary={resultSummary} />
        {reviewDecision ? (
          <p className="mt-4 text-sm leading-6 text-foreground">
            Human review: {reviewDecisionLabel(reviewDecision) ?? reviewDecision}. That decision
            closes the workflow. It does not establish the question.
          </p>
        ) : isTerminalStatus(status) ? null : status === "review_required" ? (
          <p className="mt-4 text-sm leading-6 text-muted">Human review is required.</p>
        ) : null}
        {failureReason ? (
          <p className="mt-4 text-sm leading-6 text-critical">Failure reason: {failureReason}</p>
        ) : null}
      </section>

      {children}

      <section aria-label="Audit trail" className="border border-line bg-surface px-5 py-5">
        <div className="flex flex-wrap items-baseline justify-between gap-3">
          <h2 className="font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">
            Audit trail
          </h2>
          <Link href={`/runs/${run.id}`} className="text-sm text-accent hover:underline">
            Open the run record
          </Link>
        </div>
        {newestFirst.length > 0 ? (
          <ul className="mt-4 flex flex-col gap-3">
            {newestFirst.map((event) => (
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
        )}
      </section>
    </>
  );
}

async function refreshRecords(
  runId: string,
  setters: {
    setStatus: (value: string) => void;
    setReviewDecision: (value: string | null) => void;
    setFailureReason: (value: string | null) => void;
    setResultSummary: (value: { [key: string]: JsonValue } | null) => void;
    setSteps: (value: RunStep[]) => void;
    setEvents: (update: (current: StreamEvent[]) => StreamEvent[]) => void;
  },
  gate: ReturnType<typeof createRefreshGate>,
) {
  await refreshLiveRecords({
    runId,
    gate,
    writers: setters,
    fetchDemonstration: () => fetch(`/api/v1/demonstration`, { cache: "no-store" }),
    fetchSteps: () => fetch(`/api/v1/runs/${runId}/steps`, { cache: "no-store" }),
    fetchEvents: () => fetch(`/api/v1/runs/${runId}/events?limit=100`, { cache: "no-store" }),
    parseDemonstration,
    parseSteps: parseRunStepList,
    parseEvents: parseEventList,
  });
}

function StepRecord({
  step,
  version,
  progress,
}: {
  step: RunStep;
  version: number;
  progress: string | null;
}) {
  const scenarioVersion = step.execution_metadata.scenario_version;
  return (
    <div>
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h3 className="text-base text-foreground">
          {step.sequence}. {roleLabel[step.role_key] ?? step.role_key}
        </h3>
        <p className="font-mono text-[11px] uppercase tracking-[0.14em] text-quiet">
          {progress ?? step.status}
        </p>
      </div>
      <p className="mt-2 text-sm text-muted">
        {step.agent.display_name} · {step.role.title} v{step.role.version}
      </p>
      <p className="mt-1 font-mono text-[11px] text-quiet">
        {step.provider_key} · {step.model_key} · profile v{step.model_profile_version}
        {typeof scenarioVersion === "number" ? ` · scenario v${scenarioVersion}` : ` · scenario v${version}`}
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
