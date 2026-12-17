import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { getHypothesis } from "@/lib/api";
import { isRegistryId, statusLabel, statusTone } from "@/lib/registry";

type HypothesisPageProps = {
  params: Promise<{ hypothesisId: string }>;
};

export const metadata: Metadata = {
  title: "Hypothesis",
};

export default async function HypothesisDetailPage({ params }: HypothesisPageProps) {
  const { hypothesisId } = await params;
  if (!isRegistryId(hypothesisId)) {
    notFound();
  }

  const hypothesis = await getHypothesis(hypothesisId);
  if (!hypothesis.ok) {
    if (hypothesis.status === 404) {
      notFound();
    }
    return (
      <div className="mx-auto w-full max-w-6xl border border-line bg-surface px-5 py-5">
        <p className="text-sm leading-6 text-muted">
          The observatory could not load this hypothesis.
        </p>
      </div>
    );
  }

  const record = hypothesis.record;
  const tone = statusTone(record.status);

  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-6">
      <header className="max-w-3xl">
        <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-accent">
          Hypothesis
        </p>
        <h1 className="mt-2 text-3xl font-medium tracking-tight text-foreground">{record.title}</h1>
        <p className="mt-3 text-sm leading-6 text-muted">{record.statement}</p>
        <p
          className={`mt-4 font-mono text-[11px] uppercase tracking-[0.14em] ${
            tone === "caution" ? "text-caution" : tone === "accent" ? "text-accent" : "text-quiet"
          }`}
        >
          Workflow status: {statusLabel(record.status)}
        </p>
      </header>
      <div className="max-w-3xl border border-line bg-surface px-5 py-5">
        <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">
          Research question
        </p>
        <p className="mt-2 text-sm leading-6 text-foreground">
          <Link href={`/questions/${record.question_id}`} className="hover:text-accent">
            {record.question.title}
          </Link>
        </p>
        {record.rationale ? (
          <>
            <p className="mt-4 font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">
              Rationale
            </p>
            <p className="mt-2 text-sm leading-6 text-muted">{record.rationale}</p>
          </>
        ) : null}
        {record.scope ? (
          <>
            <p className="mt-4 font-mono text-[10px] uppercase tracking-[0.16em] text-quiet">
              Scope
            </p>
            <p className="mt-2 text-sm leading-6 text-muted">{record.scope}</p>
          </>
        ) : null}
      </div>
      <Link href="/hypotheses" className="text-sm text-accent">
        All hypotheses
      </Link>
    </div>
  );
}
