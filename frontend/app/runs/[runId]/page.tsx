import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { getRun, getRunEvents, getRunSteps } from "@/lib/api";
import { displayPayload, formatActor, formatEventTimestamp, type JsonValue } from "@/lib/events";
import { isRegistryId } from "@/lib/registry";
import {
  emptyStepsText,
  executionIsSimulated,
  simulationBanner,
  stepLoadErrorText,
  stringList,
} from "@/lib/steps";
import {
  completionIsNotTruth,
  lifecycleView,
  reviewDecisionLabel,
  runLoadErrorText,
  runStatusLabel,
  runStatusTone,
  runWorkflowNote,
} from "@/lib/runs";

type RunPageProps = {
  params: Promise<{ runId: string }>;
};

export const metadata: Metadata = {
  title: "Research run",
};

export default async function RunDetailPage({ params }: RunPageProps) {
  const { runId } = await params;
  if (!isRegistryId(runId)) {
    notFound();
  }

  const loaded = await getRun(runId);
  if (!loaded.ok) {
    if (loaded.status === 404) {
      notFound();
    }
    return (
      <div className="mx-auto w-full max-w-6xl border border-line bg-surface px-5 py-5">
        <p className="text-sm leading-6 text-muted">{runLoadErrorText}</p>
      </div>
    );
  }

  const run = loaded.record;
  const events = await getRunEvents(runId);
  const steps = await getRunSteps(runId);
  const tone = runStatusTone(run.status);
  const lifecycle = lifecycleView(run.status);
  const toneClass =
    tone === "caution" ? "text-caution" : tone === "accent" ? "text-accent" : "text-quiet";

  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-6">
      <header className="max-w-3xl">
        <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-accent">
          Research run
        </p>
        <h1 className="mt-2 text-3xl font-medium tracking-tight text-foreground">{run.title}</h1>
        <p className="mt-3 text-sm leading-6 text-muted">{run.objective}</p>
        <p className={`mt-4 font-mono text-[11px] uppercase tracking-[0.14em] ${toneClass}`}>
          {runStatusLabel(run.status)}
        </p>
        <p className="mt-2 text-sm leading-6 text-quiet">{runWorkflowNote}</p>
      </header>

      <div className="grid gap-px border border-line bg-line sm:grid-cols-2">
        <div className="bg-surface px-5 py-5">
          <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">Question</p>
          <p className="mt-2 text-sm">
            <Link href={`/questions/${run.question_id}`} className="hover:text-accent">
              {run.question.title}
            </Link>
          </p>
          <p className="mt-4 font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">
            Created by
          </p>
          <p className="mt-2 text-sm text-foreground">
            {formatActor(run.created_by_type, run.created_by_id)}
          </p>
        </div>
        <div className="bg-surface px-5 py-5">
          <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">Created</p>
          <p className="mt-2 text-sm">{formatEventTimestamp(run.created_at) ?? run.created_at}</p>
          <p className="mt-4 font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">
            Updated
          </p>
          <p className="mt-2 text-sm">{formatEventTimestamp(run.updated_at) ?? run.updated_at}</p>
          <p className="mt-4 font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">
            Started
          </p>
          <p className="mt-2 text-sm">
            {run.started_at
              ? (formatEventTimestamp(run.started_at) ?? run.started_at)
              : "Not started."}
          </p>
          <p className="mt-4 font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">
            Completed
          </p>
          <p className="mt-2 text-sm">
            {run.completed_at
              ? (formatEventTimestamp(run.completed_at) ?? run.completed_at)
              : "Not completed."}
          </p>
        </div>
      </div>

      <section aria-label="Run lifecycle" className="max-w-3xl border border-line bg-surface px-5 py-5">
        <h2 className="font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">Lifecycle</h2>
        <ol className="mt-4 flex flex-col gap-2">
          {lifecycle.steps.map((step) => (
            <li key={step.status} className="flex items-baseline gap-3 text-sm">
              <span
                className={`font-mono text-[10px] uppercase tracking-[0.14em] ${
                  step.state === "current"
                    ? "text-accent"
                    : step.state === "complete"
                      ? "text-foreground"
                      : "text-quiet"
                }`}
              >
                {step.state === "current" ? "Current" : step.state === "complete" ? "Passed" : "Later"}
              </span>
              <span className={step.state === "upcoming" ? "text-quiet" : "text-foreground"}>
                {step.label}
              </span>
            </li>
          ))}
        </ol>
        {lifecycle.terminal ? (
          <p className="mt-4 text-sm text-caution">
            Terminal state: {runStatusLabel(lifecycle.terminal)}. This run cannot continue.
          </p>
        ) : null}
        {run.failure_reason ? (
          <p className="mt-3 text-sm leading-6 text-muted">{run.failure_reason}</p>
        ) : null}
      </section>

      <JsonBlock title="Proposed plan" value={run.proposed_plan} empty="No plan has been proposed." />
      <JsonBlock title="Approved plan" value={run.approved_plan} empty="No plan has been approved." />
      <JsonBlock
        title="Result summary"
        value={run.result_summary}
        empty="No result summary has been recorded."
      />
      {typeof run.result_summary?.review_decision === "string" ? (
        <p className="max-w-3xl text-sm leading-6 text-muted">
          Review decision:{" "}
          {reviewDecisionLabel(run.result_summary.review_decision) ??
            "The recorded review decision is not one of approved, rejected, or inconclusive."}
        </p>
      ) : null}
      <p className="max-w-3xl text-sm leading-6 text-quiet">{completionIsNotTruth}</p>

      <section className="max-w-3xl">
        <h2 className="text-lg font-medium tracking-tight text-foreground">Execution steps</h2>
        {!steps.ok ? <p className="mt-3 text-sm leading-6 text-muted">{stepLoadErrorText}</p> : null}
        {steps.ok && steps.items.length === 0 ? (
          <p className="mt-3 text-sm leading-6 text-muted">{emptyStepsText}</p>
        ) : null}
        {steps.ok && executionIsSimulated(steps.items) ? (
          <p className="mt-3 text-sm leading-6 text-muted">{simulationBanner}</p>
        ) : null}
        {steps.ok && steps.items.length > 0 ? (
          <ol className="mt-3 flex flex-col gap-3">
            {steps.items.map((step) => (
              <li key={step.id} className="border border-line bg-surface px-4 py-4">
                <p className="font-mono text-[11px] uppercase tracking-[0.14em] text-quiet">
                  {step.sequence} · {step.phase} · {step.status}
                </p>
                <h3 className="mt-2 text-base font-medium text-foreground">
                  {step.role.title} · {step.agent.display_name}
                </h3>
                <p className="mt-2 text-sm text-muted">
                  {step.provider_key} · {step.model_key} · profile v{step.model_profile_version}
                  {" · "}role v{step.role_version}
                </p>
                <p className="mt-2 text-sm text-quiet">
                  {step.started_at ? `Started ${step.started_at}` : "Not started."}
                  {" · "}
                  {step.completed_at ? `Completed ${step.completed_at}` : "Not completed."}
                </p>
                {step.error_code ? (
                  <p className="mt-2 text-sm text-caution">Error code: {step.error_code}</p>
                ) : null}
                {typeof step.output_payload?.summary === "string" ? (
                  <p className="mt-3 text-sm leading-6 text-foreground">{step.output_payload.summary}</p>
                ) : null}
                {stringList(step.output_payload?.uncertainties).length > 0 ? (
                  <p className="mt-2 text-sm leading-6 text-muted">
                    Uncertainties: {stringList(step.output_payload?.uncertainties).join(" ")}
                  </p>
                ) : null}
                {stringList(step.output_payload?.limitations).length > 0 ? (
                  <p className="mt-2 text-sm leading-6 text-muted">
                    Limitations: {stringList(step.output_payload?.limitations).join(" ")}
                  </p>
                ) : null}
                {stringList(step.output_payload?.counterarguments).length > 0 ? (
                  <p className="mt-2 text-sm leading-6 text-muted">
                    Counterarguments: {stringList(step.output_payload?.counterarguments).join(" ")}
                  </p>
                ) : null}
              </li>
            ))}
          </ol>
        ) : null}
      </section>

      <section className="max-w-3xl">
        <h2 className="text-lg font-medium tracking-tight text-foreground">Event timeline</h2>
        {!events.ok ? (
          <p className="mt-3 text-sm leading-6 text-muted">
            The observatory could not load events for this run.
          </p>
        ) : null}
        {events.ok && events.items.length === 0 ? (
          <p className="mt-3 text-sm leading-6 text-muted">No events are linked to this run.</p>
        ) : null}
        {events.ok && events.items.length > 0 ? (
          <ol className="mt-3 flex flex-col gap-3">
            {events.items.map((event) => (
              <li key={event.id} className="border border-line bg-surface px-4 py-4">
                <Link
                  href={`/events/${event.id}`}
                  className="break-all font-mono text-sm hover:text-accent"
                >
                  {event.event_type}
                </Link>
                <p className="mt-2 text-sm text-muted">
                  Occurred {formatEventTimestamp(event.occurred_at) ?? event.occurred_at}
                </p>
                <p className="mt-1 text-sm text-quiet">
                  {formatActor(event.actor_type, event.actor_id)}
                </p>
              </li>
            ))}
          </ol>
        ) : null}
      </section>

      <p>
        <Link href="/runs" className="text-sm text-accent">
          Back to research runs
        </Link>
      </p>
    </div>
  );
}

function JsonBlock({
  title,
  value,
  empty,
}: {
  title: string;
  value: { [key: string]: JsonValue } | null;
  empty: string;
}) {
  return (
    <section className="max-w-3xl border border-line bg-surface px-5 py-5">
      <h2 className="font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">{title}</h2>
      {value ? (
        <pre className="mt-3 overflow-x-auto whitespace-pre-wrap break-all font-mono text-xs leading-5 text-muted">
          {displayPayload(value)}
        </pre>
      ) : (
        <p className="mt-3 text-sm leading-6 text-muted">{empty}</p>
      )}
    </section>
  );
}
